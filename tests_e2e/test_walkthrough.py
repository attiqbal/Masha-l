"""docs/DEMO.md in a real browser. Each test starts with fresh cookies (a fresh tablet)."""

import re

from playwright.sync_api import Page, expect


def teacher_signin(page: Page, hub_url: str, name: str, pin: str = "1234") -> None:
    page.goto(f"{hub_url}/teacher/signin")
    page.get_by_label("Name").select_option(label=name)
    page.get_by_label("PIN").fill(pin)
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("heading", name=name)).to_be_visible()


def test_closed_tablet_asks_for_a_teacher(page: Page, hub_url, shot):
    page.goto(hub_url)
    expect(page.get_by_text("Ask your teacher")).to_be_visible()
    expect(page.locator("html")).to_have_attribute("dir", "rtl")
    shot("01-closed-tablet")


def test_wrong_pin_is_refused(page: Page, hub_url):
    page.goto(f"{hub_url}/teacher/signin")
    page.get_by_label("Name").select_option(label="Teacher B")
    page.get_by_label("PIN").fill("9999")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_text("Wrong PIN")).to_be_visible()


def test_teacher_approves_and_pupil_reads(page: Page, hub_url, shot):
    # 1. Teacher B approves and publishes the story Teacher A wrote.
    teacher_signin(page, hub_url, "Teacher B")
    shot("02-teacher-home")
    page.get_by_role("link", name="Review and approve content").click()
    page.get_by_role("link", name="زموږ ښوونځی").click()
    expect(page.get_by_text("Approvals: 0 of 1")).to_be_visible()
    shot("03-review")
    page.get_by_role("button", name="Approve").click()
    page.get_by_role("button", name="Publish to pupils").click()
    expect(page.locator(".status")).to_have_text("published")
    page.goto(f"{hub_url}/teacher")
    page.get_by_role("button", name="Sign out").click()

    # 2. Teacher A opens this tablet for Grade 5 and is signed out of it.
    teacher_signin(page, hub_url, "Teacher A")
    page.get_by_role("button", name=re.compile(r"^Grade 5")).click()
    expect(page.get_by_text("Tap your name.")).to_be_visible()
    shot("04-class-list")

    # 3. A pupil taps their name and finds the new story in the library.
    page.locator(".names button").first.click()
    page.get_by_role("link", name="📚").click()
    expect(page).to_have_url(re.compile(r"/library/?$"))
    shot("05-library")
    page.get_by_role("link", name=re.compile("زموږ ښوونځی")).click()
    expect(page.locator("html")).to_have_attribute("dir", "rtl")
    expect(page.get_by_text("زموږ ښوونځی لوی دی")).to_be_visible()
    shot("06-reader")


def test_pupil_cannot_reach_teacher_pages(page: Page, hub_url):
    teacher_signin(page, hub_url, "Teacher A")
    page.get_by_role("button", name=re.compile(r"^Grade 5")).click()
    page.locator(".names button").first.click()
    for url in ("/teacher", "/teacher/content", "/admin", "/reading-check/"):
        page.goto(hub_url + url)
        expect(page).to_have_url(re.compile(r"/teacher/signin$"))


def test_reading_check_scored_by_fixed_rules(page: Page, hub_url, shot):
    teacher_signin(page, hub_url, "Teacher A")
    page.goto(f"{hub_url}/reading-check/")
    page.get_by_role("link", name=re.compile("Grade 5")).first.click()
    shot("07-class-progress", full_page=True)
    page.locator("table a[href*='/reading-check/pupils/']").first.click()
    page.get_by_role("button", name="Open passage").click()

    page.locator("#start").click()
    words = page.locator("#passage .word")
    words.nth(1).click()  # word 2 read wrongly
    words.nth(4).click()  # word 5 read wrongly
    page.locator("#stop").click()  # tap mode switches to "last word"
    words.nth(19).click()  # reached word 20
    expect(page.locator("#att")).to_have_text("20")
    expect(page.locator("#err")).to_have_text("2")
    page.locator("#f-secs").fill("60")
    page.locator("#f-secs").dispatch_event("input")
    expect(page.locator("#wcpm")).to_have_text("18")  # (20 - 2) * 60 / 60
    shot("08-reading-check")
    page.locator("#save").click()
    expect(page).to_have_url(re.compile(r"/reading-check/results/\d+"))
    expect(page.get_by_text("orf-1").first).to_be_visible()


def test_head_teacher_sets_up_a_class_and_consent(page: Page, hub_url, shot):
    teacher_signin(page, hub_url, "Head Teacher")
    page.goto(f"{hub_url}/admin")
    page.get_by_label("New class").fill("Grade 5 B")
    page.get_by_role("button", name="Add class").click()
    page.get_by_label("Names, one per line").fill("ګلالۍ\nسپوږمۍ")
    page.get_by_role("button", name="Add to class list").click()
    expect(page.locator("input[name=name][value='سپوږمۍ']")).to_be_visible()
    shot("09-class-admin", full_page=True)

    page.get_by_role("link", name="Consent").first.click()
    page.get_by_label("Yes").check()
    page.get_by_label("Parent or guardian's name").fill("پلار")
    page.get_by_role("button", name="Save").click()
    expect(page.locator(".badge.ok").first).to_have_text("Yes")
    shot("10-consent", full_page=True)
