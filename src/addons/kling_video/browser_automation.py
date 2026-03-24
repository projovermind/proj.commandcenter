#!/usr/bin/env python3
"""
Kling AI 브라우저 자동화 모듈 (Playwright)

파이프라인:
1. Chromium 실행 → app.klingai.com 접속
2. Google OAuth 자동 로그인
3. omni/new 페이지에서 설정 조정 (720p, 5s/10s, 1:1 등)
4. 프롬프트 입력 (@캐릭터 처리 포함)
5. 영상 생성 (대기 없이 바로 다음 분절로)
6. 분절마다 8~9 반복
7. 전체 완료 후 에셋 페이지에서 일괄 다운로드
"""

import asyncio
import json
import re
import os
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional

from .kling_utils import (
    KLING_OMNI_URL,
    KLING_ASSETS_URL,
    KLING_MAIN_URL,
    DOWNLOAD_DIR,
    GOOGLE_EMAIL,
    GOOGLE_PASSWORD,
    VIDEO_CHANNEL_ID,
    count_kling_chars,
    parse_prompt_with_characters,
)


class KlingBrowserAutomation:
    """Kling AI 브라우저 자동화 - 영상 생성 + 다운로드"""

    def __init__(self, headless: bool = False):
        self.headless = headless
        self.browser = None
        self.context = None
        self.page = None
        self._playwright = None
        self.downloaded_files: List[Path] = []

    # ============================================
    # 브라우저 생명주기
    # ============================================

    async def launch(self):
        """브라우저 실행"""
        from playwright.async_api import async_playwright
        self._playwright = await async_playwright().start()

        self.browser = await self._playwright.chromium.launch(
            headless=self.headless,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-extensions',
                '--no-sandbox',
                '--disable-infobars',
                '--disable-dev-shm-usage'
            ]
        )
        self.context = await self.browser.new_context(
            accept_downloads=True,
            user_agent=(
                'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                'AppleWebKit/537.36 (KHTML, like Gecko) '
                'Chrome/120.0.0.0 Safari/537.36'
            )
        )
        self.page = await self.context.new_page()
        print("[Browser] 브라우저 실행 완료", flush=True)

    async def close(self):
        """브라우저 종료"""
        if self.browser:
            await self.browser.close()
        if self._playwright:
            await self._playwright.stop()
        print("[Browser] 브라우저 종료", flush=True)

    # ============================================
    # 로그인
    # ============================================

    async def _is_logged_in(self) -> bool:
        """로그인 상태 확인 (원클릭 로그인 or klingLoginButton 보이면 미로그인)"""
        result = await self.page.evaluate('''() => {
            const btn = document.querySelector('[data-test-id="klingLoginButton"]');
            if (btn && btn.offsetHeight > 0) return false;
            const els = document.querySelectorAll('*');
            for (const el of els) {
                if (el.textContent.trim() === '원클릭 로그인' && el.offsetHeight > 0) return false;
            }
            return true;
        }''')
        return result

    async def _dismiss_overlays(self):
        """프로모션 오버레이 닫기 (login-container 제외)"""
        await self.page.evaluate('''() => {
            document.querySelectorAll('.el-overlay').forEach(ov => {
                if (ov.offsetHeight > 0 && !ov.querySelector('.login-container')) {
                    const btn = ov.querySelector('[class*="close"]');
                    if (btn) btn.click();
                    else { ov.style.display = 'none'; ov.style.pointerEvents = 'none'; }
                }
            });
        }''')
        await self.page.wait_for_timeout(500)

    async def login(self) -> bool:
        """Google OAuth 자동 로그인 (omni 페이지에서 직접)"""
        print("[Login] omni 페이지 이동...", flush=True)
        await self.page.goto(KLING_OMNI_URL, wait_until='domcontentloaded')
        await self.page.wait_for_timeout(5000)

        # 프로모션 오버레이 닫기
        await self._dismiss_overlays()

        if await self._is_logged_in():
            print("[Login] 이미 로그인됨", flush=True)
            return True

        print("[Login] 로그인 시작...", flush=True)

        # 1) "원클릭 로그인" 또는 사이드바 "로그인" JS 클릭 → 로그인 모달 열기
        await self.page.evaluate('''() => {
            const els = document.querySelectorAll('*');
            for (const el of els) {
                const t = el.textContent.trim();
                if ((t === '원클릭 로그인' || t === '로그인') && el.offsetHeight > 0 && el.children.length === 0) {
                    const btn = el.closest('button, div[class*="button"], [role="button"]') || el;
                    btn.click();
                    return;
                }
            }
        }''')
        await self.page.wait_for_timeout(2000)

        # 2) login-container 안의 "구글 계정으로 로그인하기" 클릭
        pages_before = len(self.context.pages)
        await self.page.evaluate('''() => {
            const lc = document.querySelector('.login-container');
            if (!lc) return;
            const btns = lc.querySelectorAll('.sign-in-button');
            for (const btn of btns) {
                if (btn.textContent.includes('구글')) {
                    btn.click();
                    return;
                }
            }
        }''')
        await self.page.wait_for_timeout(4000)

        # 새 탭(Google OAuth) 확인
        if len(self.context.pages) > pages_before:
            self.page = self.context.pages[-1]
            print("[Login] Google OAuth 탭 이동", flush=True)
            await self.page.wait_for_timeout(3000)

        # 3) 이메일 입력
        for selector in ['input[type="email"]', '#identifierId']:
            try:
                field = self.page.locator(selector).first
                if await field.is_visible(timeout=5000):
                    await field.fill(GOOGLE_EMAIL)
                    print("[Login] 이메일 입력 완료", flush=True)
                    break
            except:
                continue

        try:
            await self.page.locator('#identifierNext, button:has-text("다음"), button:has-text("Next")').first.click()
            await self.page.wait_for_timeout(5000)
        except:
            pass

        # 4) 비밀번호 입력
        for selector in ['input[type="password"]', 'input[name="Passwd"]']:
            try:
                field = self.page.locator(selector).first
                if await field.is_visible(timeout=5000):
                    await field.fill(GOOGLE_PASSWORD)
                    print("[Login] 비밀번호 입력 완료", flush=True)
                    break
            except:
                continue

        try:
            await self.page.locator('#passwordNext, button:has-text("다음"), button:has-text("Next")').first.click()
            await self.page.wait_for_timeout(8000)
        except:
            pass

        # 5) OAuth 동의 화면
        for selector in ['button:has-text("Continue")', 'button:has-text("계속")', 'button:has-text("Allow")', '#submit_approve_access']:
            try:
                btn = self.page.locator(selector).first
                if await btn.is_visible(timeout=3000):
                    await btn.click()
                    print("[Login] OAuth 동의 완료", flush=True)
                    await self.page.wait_for_timeout(3000)
                    break
            except:
                continue

        # OAuth 탭이 닫힐 때까지 대기 (page가 닫혔을 수 있으므로 asyncio.sleep 사용)
        await asyncio.sleep(5)

        # 남아있는 페이지 중 첫 번째(원래 탭)로 복귀
        pages = self.context.pages
        if pages:
            self.page = pages[0]
            await asyncio.sleep(3)
        else:
            # 모든 페이지 닫힌 경우 새 페이지 생성
            self.page = await self.context.new_page()

        # omni 페이지 리로드 (로그인 반영)
        try:
            await self.page.goto(KLING_OMNI_URL, wait_until='domcontentloaded')
            await self.page.wait_for_timeout(5000)
            await self._dismiss_overlays()
        except Exception as e:
            print(f"[Login] 리로드 실패, 새 페이지 생성: {e}", flush=True)
            self.page = await self.context.new_page()
            await self.page.goto(KLING_OMNI_URL, wait_until='domcontentloaded')
            await self.page.wait_for_timeout(5000)
            await self._dismiss_overlays()

        logged_in = await self._is_logged_in()
        print(f"[Login] 로그인 {'성공' if logged_in else '실패'}", flush=True)
        return logged_in

    # ============================================
    # omni/new 페이지 설정
    # ============================================

    async def _navigate_to_omni(self):
        """omni/new 페이지로 이동 + 로딩 대기"""
        await self.page.goto(KLING_OMNI_URL, wait_until='domcontentloaded')
        await self.page.wait_for_timeout(5000)
        await self._dismiss_overlays()
        print("[Settings] omni/new 페이지 로딩 완료", flush=True)

    async def _open_setting_popover(self):
        """설정 드롭다운(.omni-setting-popover) 열기"""
        await self.page.evaluate('''() => {
            const el = document.querySelector('.setting-select');
            if (el) el.click();
        }''')
        await self.page.wait_for_timeout(1000)

    async def _close_setting_popover(self):
        """설정 드롭다운 닫기"""
        await self.page.keyboard.press('Escape')
        await self.page.wait_for_timeout(500)

    async def _configure_settings(self, original_text: str):
        """
        설정 일괄 조정: 720p, 1:1, 5s/7s/10s, 1장
        드롭다운(.omni-setting-popover) 한 번 열고 모두 설정

        생성 시간 기준 (원문 글자수):
        - 30자 미만 → 5s
        - 40자 미만 → 7s
        - 40자 이상 → 10s
        """
        char_count = len(original_text)
        if char_count < 30:
            target_duration = "5"
        elif char_count < 40:
            target_duration = "7"
        else:
            target_duration = "10"
        print(f"[Settings] 원문 글자수: {char_count} -> {target_duration}s", flush=True)

        # 설정 드롭다운 열기
        await self._open_setting_popover()

        # 720p 선택 (model_mode_std)
        await self.page.evaluate('''() => {
            const el = document.querySelector('.option-tab-item.model_mode_std');
            if (el && !el.classList.contains('active')) el.click();
        }''')
        print("[Settings] 720p 선택", flush=True)
        await self.page.wait_for_timeout(300)

        # 생성 시간 선택 (duration_5 or duration_10)
        await self.page.evaluate('''(dur) => {
            const el = document.querySelector('.option-tab-item.duration_' + dur);
            if (el && !el.classList.contains('active')) el.click();
        }''', target_duration)
        print(f"[Settings] {target_duration}s 선택", flush=True)
        await self.page.wait_for_timeout(300)

        # 비율 1:1 선택 (텍스트로 찾기)
        await self.page.evaluate('''() => {
            const tabs = document.querySelectorAll('.omni-setting-popover .option-tab-item');
            for (const tab of tabs) {
                const inner = tab.querySelector('.inner');
                if (inner && inner.textContent.trim() === '1:1' && !tab.classList.contains('active')) {
                    tab.click();
                    return;
                }
            }
        }''')
        print("[Settings] 1:1 비율 선택", flush=True)
        await self.page.wait_for_timeout(300)

        # 수량 1 선택 (텍스트로 찾기)
        await self.page.evaluate('''() => {
            const popover = document.querySelector('.omni-setting-popover');
            if (!popover) return;
            const tabs = popover.querySelectorAll('.option-tab-item');
            for (const tab of tabs) {
                const inner = tab.querySelector('.inner');
                if (inner && inner.textContent.trim() === '1' && !tab.classList.contains('active')) {
                    tab.click();
                    return;
                }
            }
        }''')
        print("[Settings] 1장 선택", flush=True)

        # 드롭다운 닫기
        await self._close_setting_popover()

    async def _disable_sound_sync(self):
        """사운드 영상 동기화 해제 (.has-native-audio 클릭)"""
        # 체크 상태 확인: icon-checkbox-checked-secondary 이면 체크됨
        is_checked = await self.page.evaluate('''() => {
            const el = document.querySelector('.has-native-audio');
            if (!el) return null;
            const svg = el.querySelector('use');
            if (!svg) return null;
            return svg.getAttribute('xlink:href').includes('checked');
        }''')

        if is_checked is None:
            print("[Settings] 사운드 동기화 요소 미발견", flush=True)
            return
        if is_checked:
            await self.page.evaluate("() => document.querySelector('.has-native-audio').click()")
            print("[Settings] 사운드 동기화 해제 완료", flush=True)
        else:
            print("[Settings] 사운드 동기화 이미 해제됨", flush=True)

    async def _disable_smart_multishot(self):
        """스마트 멀티샷 해제 (.smart-storyboard-switch 클릭)"""
        is_checked = await self.page.evaluate('''() => {
            const el = document.querySelector('.smart-storyboard-switch');
            if (!el) return null;
            const svg = el.querySelector('use');
            if (!svg) return null;
            return svg.getAttribute('xlink:href').includes('checked');
        }''')

        if is_checked is None:
            print("[Settings] 스마트 멀티샷 요소 미발견", flush=True)
            return
        if is_checked:
            await self.page.evaluate("() => document.querySelector('.smart-storyboard-switch').click()")
            print("[Settings] 스마트 멀티샷 해제 완료", flush=True)
        else:
            print("[Settings] 스마트 멀티샷 이미 해제됨", flush=True)

    # ============================================
    # 프롬프트 입력 (@캐릭터 처리)
    # ============================================

    async def _find_prompt_field(self):
        """프롬프트 입력 필드 찾기 (tiptap ProseMirror contenteditable)"""
        for selector in [
            '.tiptap.ProseMirror[contenteditable="true"]',
            '[contenteditable="true"]',
            'div[role="textbox"]',
            'textarea',
        ]:
            try:
                field = self.page.locator(selector).first
                if await field.is_visible(timeout=2000):
                    return field
            except:
                continue
        return None

    async def _input_prompt(self, prompt: str):
        """
        프롬프트 입력 (@캐릭터 처리 포함)

        로직:
        1. 프롬프트를 text / @character 파트로 분리
        2. text 파트는 keyboard.insertText()로 입력
        3. @character 파트:
           a) "@" 입력 → 팝업에서 캐릭터 선택
           b) 없으면 "주체 라이브러리"에서 선택
           c) 선택 후 → End 키로 커서를 끝으로 이동
        """
        parts = parse_prompt_with_characters(prompt)
        has_character = any(p["type"] == "character" for p in parts)

        prompt_field = await self._find_prompt_field()
        if not prompt_field:
            print("[Prompt] 입력 필드를 찾을 수 없음", flush=True)
            await self._save_debug("prompt_field_not_found")
            return False

        await prompt_field.click()
        await self.page.wait_for_timeout(500)

        if not has_character:
            # @캐릭터 없으면 insertText로 직접 입력
            await self.page.keyboard.insert_text(prompt)
            print(f"[Prompt] 단순 입력 완료: {prompt[:60]}...", flush=True)
            return True

        # @캐릭터가 있는 경우: 파트별 처리
        for i, part in enumerate(parts):
            if part["type"] == "text":
                content = part["content"]
                if content:
                    await self.page.keyboard.insert_text(content)
                    await self.page.wait_for_timeout(500)
                    print(f"[Prompt] 텍스트 입력: {content[:50]}...", flush=True)

            elif part["type"] == "character":
                char_name = part["name"]
                print(f"[Prompt] @캐릭터 처리: {char_name}", flush=True)
                await self._insert_character(char_name)

        await self.page.wait_for_timeout(500)
        print(f"[Prompt] 프롬프트 입력 완료", flush=True)
        return True

    async def _insert_character(self, char_name: str):
        """
        @캐릭터 삽입:
        1. "@" 입력 → 팝업 대기
        2. 팝업에서 캐릭터명 검색/선택
        3. 없으면 주체 라이브러리에서 선택
        4. 선택 후 End 키로 커서를 입력 끝으로 이동
        """
        # 1) "@" 입력
        await self.page.keyboard.type('@')
        await self.page.wait_for_timeout(1500)

        # 2) #klingMentionList 팝업에서 캐릭터 찾기 (Playwright locator)
        char_selected = False

        # klingMentionList 내부 버튼에서 캐릭터 이름으로 선택
        mention_selectors = [
            f'#klingMentionList button:has-text("{char_name}")',
            f'#klingMentionList >> text="{char_name}"',
            f'.mention-list button:has-text("{char_name}")',
            f'[class*="mention"] >> text="{char_name}"',
            f'[class*="list"] >> text="{char_name}"',
        ]
        for selector in mention_selectors:
            try:
                item = self.page.locator(selector).first
                if await item.is_visible(timeout=2000):
                    await item.click()
                    char_selected = True
                    print(f"[Character] 팝업에서 선택: {char_name}", flush=True)
                    break
            except:
                continue

        if not char_selected:
            # 3) 팝업에 없으면 → 주체 라이브러리
            print(f"[Character] 팝업에 없음 → 주체 라이브러리 탐색", flush=True)
            char_selected = await self._select_from_library(char_name)

        if not char_selected:
            print(f"[Character] 캐릭터 선택 실패: {char_name}", flush=True)
            await self.page.keyboard.press('Backspace')
            return

        await self.page.wait_for_timeout(800)

        # 4) 프롬프트 필드로 포커스 복원 + 커서를 끝으로 이동
        await self.page.evaluate('''() => {
            const el = document.querySelector('[contenteditable="true"]');
            if (!el) return;
            el.focus();
            const range = document.createRange();
            const sel = window.getSelection();
            range.selectNodeContents(el);
            range.collapse(false);
            sel.removeAllRanges();
            sel.addRange(range);
        }''')
        await self.page.wait_for_timeout(300)
        print(f"[Character] 커서 보정 완료 (focus + cursor end)", flush=True)

    async def _select_from_library(self, char_name: str) -> bool:
        """주체 라이브러리에서 캐릭터 선택"""
        # 라이브러리 버튼 찾기
        library_selectors = [
            'text=Subject Library',
            'text=주체 라이브러리',
            'text=Character Library',
            'text=Library',
            'button:has-text("Library")',
            '[class*="library"]',
            '[class*="subject"]',
        ]

        library_opened = False
        for selector in library_selectors:
            try:
                btn = self.page.locator(selector).first
                if await btn.is_visible(timeout=1500):
                    await btn.click()
                    library_opened = True
                    print(f"[Library] 라이브러리 열기: {selector}", flush=True)
                    await self.page.wait_for_timeout(1500)
                    break
            except:
                continue

        if not library_opened:
            print("[Library] 라이브러리 버튼 미발견", flush=True)
            return False

        # 캐릭터 찾기 & 선택
        char_selectors = [
            f'text="{char_name}"',
            f'[title="{char_name}"]',
            f'img[alt="{char_name}"]',
            f'div:has-text("{char_name}")',
        ]

        for selector in char_selectors:
            try:
                item = self.page.locator(selector).first
                if await item.is_visible(timeout=2000):
                    await item.click()
                    print(f"[Library] 캐릭터 선택: {char_name}", flush=True)
                    await self.page.wait_for_timeout(500)

                    # "사용" 또는 "확인" 버튼 클릭
                    for confirm_sel in [
                        'button:has-text("Use")',
                        'button:has-text("사용")',
                        'button:has-text("Confirm")',
                        'button:has-text("확인")',
                        'button:has-text("Add")',
                    ]:
                        try:
                            confirm_btn = self.page.locator(confirm_sel).first
                            if await confirm_btn.is_visible(timeout=1000):
                                await confirm_btn.click()
                                print(f"[Library] 사용 확인 클릭", flush=True)
                                await self.page.wait_for_timeout(500)
                                break
                        except:
                            continue

                    return True
            except:
                continue

        # 라이브러리 닫기
        await self._close_popups()
        print(f"[Library] 캐릭터 미발견: {char_name}", flush=True)
        return False

    # ============================================
    # 영상 생성
    # ============================================

    async def create_video(self, prompt: str, original_text: str = "") -> bool:
        """
        omni/new 페이지에서 영상 생성

        1. omni/new 이동
        2. 설정 (720p, 1:1, 5s/7s/10s, 1장, 사운드off, 멀티샷off)
        3. 프롬프트 입력 (@캐릭터 포함)
        4. 생성 클릭
        """
        # 1) 페이지 이동
        await self._navigate_to_omni()

        # 2) 설정 조정 (드롭다운 한 번 열어서 720p, 시간, 1:1, 1장)
        await self._configure_settings(original_text)
        await self._disable_sound_sync()
        await self._disable_smart_multishot()
        await self.page.wait_for_timeout(500)

        # 3) 프롬프트 입력
        success = await self._input_prompt(prompt)
        if not success:
            return False

        await self.page.wait_for_timeout(1000)

        # 4) 생성 버튼 클릭 (.button-pay 또는 텍스트 "생성")
        clicked = await self.page.evaluate('''() => {
            const btn = document.querySelector('.button-pay');
            if (btn && btn.offsetHeight > 0) { btn.click(); return true; }
            const allBtns = document.querySelectorAll('button');
            for (const b of allBtns) {
                if (b.textContent.trim() === '생성' || b.textContent.trim() === 'Generate') {
                    b.click(); return true;
                }
            }
            return false;
        }''')

        if clicked:
            print("[Create] 생성 버튼 클릭 완료", flush=True)
            await self.page.wait_for_timeout(2000)
            return True

        print("[Create] 생성 버튼을 찾을 수 없음", flush=True)
        await self._save_debug("generate_not_found")
        return False

    # ============================================
    # 에셋 페이지 다운로드
    # ============================================

    async def download_from_assets(self, expected_count: int, max_wait_minutes: int = 30) -> List[Path]:
        """
        에셋 페이지에서 완성된 영상 다운로드

        1. 에셋 페이지로 이동
        2. 영상 완성될 때까지 폴링 (최대 max_wait_minutes분)
        3. 완성된 영상 다운로드
        4. 다운로드된 파일 경로 리스트 반환
        """
        print(f"\n[Download] 에셋 페이지로 이동 ({expected_count}개 영상 대기)...", flush=True)
        await self.page.goto(KLING_ASSETS_URL, wait_until='domcontentloaded')
        await self.page.wait_for_timeout(5000)
        await self._dismiss_overlays()

        # 디버그: 에셋 페이지 초기 상태 저장
        await self._save_debug("assets_initial")

        downloaded = []
        poll_interval = 30  # 30초마다 체크
        max_polls = (max_wait_minutes * 60) // poll_interval

        for poll in range(max_polls):
            # 페이지 새로고침 (처음 제외)
            if poll > 0:
                await self.page.reload(wait_until='domcontentloaded')
                await self.page.wait_for_timeout(3000)
                await self._dismiss_overlays()

            # 완성된 영상 수 확인
            status = await self._check_asset_status(expected_count)
            completed = status.get("completed", 0)
            processing = status.get("processing", 0)
            failed = status.get("failed", 0)

            print(f"[Download] 폴링 {poll+1}/{max_polls}: 완료={completed}, 처리중={processing}, 실패={failed}", flush=True)

            if completed >= expected_count or (completed + failed >= expected_count):
                break

            if completed + processing + failed == 0 and poll > 2:
                print("[Download] 에셋을 찾을 수 없음 - 중단", flush=True)
                await self._save_debug("assets_not_found")
                break

            print(f"[Download] {poll_interval}초 대기...", flush=True)
            await asyncio.sleep(poll_interval)

        # 완성된 영상 다운로드
        if completed > 0:
            downloaded = await self._download_completed_videos(expected_count)

        print(f"[Download] 다운로드 완료: {len(downloaded)}개", flush=True)
        self.downloaded_files = downloaded
        return downloaded

    async def _check_asset_status(self, expected_count: int) -> dict:
        """에셋 페이지에서 최근 영상들의 상태 확인"""
        status = await self.page.evaluate('''(count) => {
            let completed = 0, processing = 0, failed = 0;

            // 에셋 카드/아이템 찾기 (여러 셀렉터 시도)
            const selectors = [
                '.asset-card', '.material-card', '.video-card',
                '[class*="asset-item"]', '[class*="material-item"]',
                '[class*="card"]'
            ];

            let items = [];
            for (const sel of selectors) {
                items = document.querySelectorAll(sel);
                if (items.length > 0) break;
            }

            // 최근 count개만 확인
            const checkItems = Array.from(items).slice(0, count);

            for (const item of checkItems) {
                const text = item.textContent || '';
                const html = item.innerHTML || '';

                // 다운로드 버튼이 있으면 완료
                const dlBtn = item.querySelector(
                    '[class*="download"], button[title*="download"], button[title*="다운로드"], ' +
                    'a[download], [class*="Download"]'
                );
                if (dlBtn) {
                    completed++;
                    continue;
                }

                // 비디오 태그가 있으면 완료 (재생 가능 = 완성)
                const video = item.querySelector('video');
                if (video && video.src) {
                    completed++;
                    continue;
                }

                // 실패 표시
                if (text.includes('실패') || text.includes('fail') || text.includes('error') ||
                    html.includes('fail') || html.includes('error')) {
                    failed++;
                    continue;
                }

                // 그 외 처리 중
                processing++;
            }

            return { completed, processing, failed, totalItems: items.length };
        }''', expected_count)
        return status

    async def _download_completed_videos(self, expected_count: int) -> List[Path]:
        """완성된 영상들 다운로드"""
        downloaded = []

        # 방법 1: 각 카드의 다운로드 버튼 클릭
        for i in range(expected_count):
            try:
                dl_path = await self._download_single_video(i)
                if dl_path:
                    downloaded.append(dl_path)
            except Exception as e:
                print(f"[Download] {i+1}번째 다운로드 실패: {e}", flush=True)

        return downloaded

    async def _download_single_video(self, index: int) -> Optional[Path]:
        """단일 영상 다운로드 (hover → 다운로드 버튼 클릭)"""
        # 카드 요소에 hover하여 다운로드 버튼 표시
        card_selectors = [
            '.asset-card', '.material-card', '.video-card',
            '[class*="asset-item"]', '[class*="material-item"]',
        ]

        card = None
        for sel in card_selectors:
            items = self.page.locator(sel)
            cnt = await items.count()
            if cnt > index:
                card = items.nth(index)
                break

        if not card:
            # fallback: 모든 카드류 요소
            all_cards = self.page.locator('[class*="card"]')
            cnt = await all_cards.count()
            if cnt > index:
                card = all_cards.nth(index)

        if not card:
            print(f"[Download] {index+1}번째 카드를 찾을 수 없음", flush=True)
            return None

        # hover하여 액션 버튼 표시
        await card.hover()
        await self.page.wait_for_timeout(1000)

        # 다운로드 버튼 클릭 → Playwright download 이벤트 수신
        dl_selectors = [
            '[class*="download"]',
            'button[title*="download"]',
            'button[title*="다운로드"]',
            '[class*="Download"]',
            'a[download]',
            'button:has-text("다운로드")',
            'button:has-text("Download")',
        ]

        for sel in dl_selectors:
            try:
                btn = card.locator(sel).first
                if await btn.is_visible(timeout=1000):
                    # 다운로드 이벤트 수신
                    async with self.page.expect_download(timeout=30000) as dl_info:
                        await btn.click()

                    download = await dl_info.value
                    save_path = DOWNLOAD_DIR / f"분절{index+1}.mp4"
                    await download.save_as(str(save_path))
                    print(f"[Download] 저장: {save_path}", flush=True)
                    return save_path
            except Exception:
                continue

        # fallback: video 태그의 src를 직접 다운로드
        video_url = await card.evaluate('''(el) => {
            const v = el.querySelector('video');
            return v ? (v.src || v.querySelector('source')?.src || '') : '';
        }''')

        if video_url:
            print(f"[Download] video src 직접 다운로드: {video_url[:80]}...", flush=True)
            save_path = DOWNLOAD_DIR / f"분절{index+1}.mp4"

            # fetch로 다운로드
            await self.page.evaluate('''async (args) => {
                const [url, _] = args;
                const resp = await fetch(url);
                const blob = await resp.blob();
                const a = document.createElement('a');
                a.href = URL.createObjectURL(blob);
                a.download = 'video.mp4';
                a.click();
            }''', [video_url, ""])

            # Playwright download 이벤트 대기
            try:
                async with self.page.expect_download(timeout=30000) as dl_info:
                    pass
                download = await dl_info.value
                await download.save_as(str(save_path))
                print(f"[Download] 저장 (video src): {save_path}", flush=True)
                return save_path
            except:
                pass

        print(f"[Download] {index+1}번째 다운로드 버튼 미발견", flush=True)
        await self._save_debug(f"download_btn_not_found_{index}")
        return None

    # ============================================
    # 전체 파이프라인 (생성 → 다운로드)
    # ============================================

    async def process_prompts(self, prompts: List[Dict[str, str]]) -> int:
        """
        모든 프롬프트를 연속으로 생성 (대기 없음)
        생성 버튼 누르고 바로 다음 분절 프롬프트 입력 → 생성 반복

        Returns:
            성공적으로 생성 요청한 수
        """
        success_count = 0

        for i, item in enumerate(prompts, 1):
            prompt = item.get("prompt", "")
            text = item.get("text", "")

            print(f"\n{'='*50}", flush=True)
            print(f"[{i}/{len(prompts)}] 생성 요청", flush=True)
            print(f"  원문: {text[:40]}...", flush=True)
            print(f"  프롬프트: {prompt[:60]}...", flush=True)
            print(f"{'='*50}", flush=True)

            success = await self.create_video(prompt, original_text=text)

            if success:
                success_count += 1
                print(f"[{i}/{len(prompts)}] 생성 요청 완료", flush=True)
            else:
                print(f"[{i}/{len(prompts)}] 생성 요청 실패", flush=True)

        print(f"\n[Pipeline] 전체 생성 요청 완료: {success_count}/{len(prompts)}", flush=True)
        return success_count

    # ============================================
    # 유틸리티
    # ============================================

    def extract_prompts(self, text: str) -> List[Dict[str, str]]:
        """
        프롬프트 포함 대본에서 프롬프트 추출

        지원 형식:
        1) [분절N: 프롬프트]  (인라인)
        2) 원문: ...\n프롬프트: ...  (여러 줄)
        3) [프롬프트]  (단순 대괄호)
        """
        # 패턴 1: [분절N: 프롬프트] (인라인)
        pattern1 = re.findall(r'\[분절\d+:\s*([^\]]+)\]', text)
        if pattern1:
            parts = re.split(r'\[분절\d+:[^\]]+\]', text)
            return [
                {"prompt": p.strip(), "text": parts[i].strip() if i < len(parts) else ""}
                for i, p in enumerate(pattern1)
            ]

        # 패턴 2: 원문: ...\n프롬프트: ...  (여러 줄 블록)
        blocks = re.findall(
            r'원문:\s*(.+?)\n\s*프롬프트:\s*(.+?)(?=\n\s*\n|\n\s*\[분절|\Z)',
            text, re.DOTALL
        )
        if blocks:
            return [
                {"prompt": prompt.strip(), "text": orig.strip()}
                for orig, prompt in blocks
            ]

        # 패턴 3: [프롬프트] (단순 대괄호)
        pattern3 = re.findall(r'\[([^\]]+)\]', text)
        if pattern3:
            parts = re.split(r'\[[^\]]+\]', text)
            return [
                {"prompt": p.strip(), "text": parts[i].strip() if i < len(parts) else ""}
                for i, p in enumerate(pattern3)
            ]

        return []

    async def _close_popups(self):
        """팝업/모달 닫기"""
        try:
            await self.page.keyboard.press('Escape')
            await self.page.wait_for_timeout(500)
            await self.page.keyboard.press('Escape')
            await self.page.wait_for_timeout(500)
        except:
            pass

    async def _save_debug(self, label: str):
        """디버그 스크린샷 + HTML 저장"""
        try:
            ts = datetime.now().strftime('%Y%m%d_%H%M%S')
            await self.page.screenshot(
                path=str(DOWNLOAD_DIR / f"debug_{label}_{ts}.png"),
                full_page=True
            )
            html = await self.page.content()
            with open(DOWNLOAD_DIR / f"debug_{label}_{ts}.html", "w", encoding="utf-8") as f:
                f.write(html)
            print(f"[Debug] 저장됨: debug_{label}_{ts}", flush=True)
        except Exception as e:
            print(f"[Debug] 저장 실패: {e}", flush=True)


# ============================================
# 메인 실행
# ============================================

async def run_pipeline(script: str, headless: bool = False) -> dict:
    """
    전체 파이프라인 실행
    - 로그인 → 프롬프트 추출 → 연속 생성 → 에셋 페이지 다운로드

    Returns:
        {"generated": int, "downloaded": List[str]}
    """
    automation = KlingBrowserAutomation(headless=headless)
    result = {"generated": 0, "downloaded": []}

    try:
        await automation.launch()

        logged_in = await automation.login()
        if not logged_in:
            print("[Pipeline] 로그인 실패 - 계속 시도 (설정은 로그인 없이도 가능)", flush=True)

        prompts = automation.extract_prompts(script)
        if not prompts:
            print("[Pipeline] 프롬프트 없음 - 중단", flush=True)
            return result

        print(f"[Pipeline] {len(prompts)}개 프롬프트 추출", flush=True)

        success_count = await automation.process_prompts(prompts)
        result["generated"] = success_count

        print(f"\n[Pipeline] 생성 요청 완료: {success_count}/{len(prompts)}", flush=True)

        # 에셋 페이지에서 다운로드
        if success_count > 0:
            downloaded = await automation.download_from_assets(
                expected_count=success_count,
                max_wait_minutes=30
            )
            result["downloaded"] = [str(p) for p in downloaded]

        print(f"[Pipeline] 최종 완료: 생성={result['generated']}, 다운로드={len(result['downloaded'])}", flush=True)
        return result

    finally:
        await automation.close()


def main():
    """CLI 실행"""
    import argparse

    parser = argparse.ArgumentParser(description='Kling AI Browser Automation')
    parser.add_argument('--script', type=str, help='프롬프트 포함 대본')
    parser.add_argument('--file', type=str, help='대본 파일 경로')
    parser.add_argument('--headless', action='store_true', help='헤드리스 모드')
    args = parser.parse_args()

    if args.file:
        with open(args.file, 'r', encoding='utf-8') as f:
            script = f.read()
    elif args.script:
        script = args.script
    else:
        script = input("프롬프트 포함 대본을 입력하세요:\n")

    success_count = asyncio.run(run_pipeline(script, headless=args.headless))

    output = {
        "status": "pipeline_complete",
        "generated": success_count,
        "message": f"{success_count}개 영상 생성 요청 완료. 에셋 페이지에서 완성 후 다운로드하세요."
    }
    print(f"\n=== JSON_OUTPUT ===")
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
