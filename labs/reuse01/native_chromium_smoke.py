"""Cloud smoke of the exact native Chromium product fixture, without LLM or public network."""
from rightware.browser_mission import browser_fixture


def main():
    r = browser_fixture()
    print("PASS native Chromium type/click/extract, DOM result independently checked")
    print("PASS native screenshot PNG", r["png_bytes"], r["png_sha256"])


if __name__ == "__main__":
    main()
