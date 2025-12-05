from __future__ import annotations

import asyncio
import random

from playwright.async_api import Page


async def human_type(page: Page, selector: str, text: str) -> None:
    await page.click(selector)

    for char in text:
        delay_ms = random.gauss(80, 20)
        delay_ms = max(25, delay_ms)

        # occasional longer pauses like you're thinking
        if random.random() < 0.05:
            delay_ms += random.uniform(120, 350)

        await page.keyboard.press(char)
        await asyncio.sleep(delay_ms / 1000)
