from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=__import__("os").getenv("CHROME_PATH"))
    pg = b.new_page()
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    import csv
    from collections import Counter

    def totals(name, field):
        with open("output/" + name + ".csv", encoding="utf8") as f:
            return Counter(row[field] for row in csv.DictReader(f))

    sales = totals("sales", "lead_gen_source")
    marketing = totals("education", "source")
    pg.goto(Path("output/EduGrowth.html").resolve().as_uri())
    assert not errors, errors
    for w in [1280, 390]:
        pg.set_viewport_size({"width": w, "height": 850})
        for i in range(6):
            pg.locator("nav button").nth(i).click(timeout=2000)
            assert pg.evaluate("document.body.scrollWidth<=innerWidth")
            if i == 2:
                assert "1.99×" in pg.inner_text("#view")
            if i == 4:
                assert "81.64%" in pg.inner_text("#view")
            if i == 0:
                assert "0.116" in pg.inner_text("#view")
            if 0 < i < 5:
                for j in range(pg.locator("option").count()):
                    pg.select_option("#source", index=j)
                    if i <= 3:
                        counts = marketing if i <= 2 else sales
                        key = pg.input_value("#source")
                        expected = counts[key] if key else sum(counts.values())
                        assert (
                            int(
                                pg.locator("#view article strong")
                                .first.inner_text()
                                .replace(",", "")
                            )
                            == expected
                        )
                    assert "NaN" not in pg.inner_text("#view")
            if i == 5:
                assert "₹6,50,000" in pg.locator("#results").inner_text()
                pg.select_option("#base", index=1)
                for k in ["target", "cost", "fee"]:
                    pg.locator("#" + k).press("Home")
                assert pg.input_value("#ad") == "0"
                for k in ["cost", "ad", "share", "target", "fee"]:
                    pg.locator("#" + k).press("End")
                assert "9,240" in pg.inner_text("#results")
                pg.locator("#resetAssumptions").click()
                assert pg.input_value("#target") == "25"
                assert "₹6,50,000" in pg.inner_text("#results")
                assert "Infinity" not in pg.inner_text("main")
    assert not errors, errors
