from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path="/usr/bin/chromium", args=["--no-sandbox"]
    )
    page = browser.new_page(viewport={"width": 390, "height": 844})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    config = dict(
        contacts=[
            dict(name="Test", on=True, user="test"),
            dict(name="Other", on=True, user="other"),
            dict(name="Off", on=False, user="off"),
        ],
        mode="echo",
        pipe="",
        user="agent",
        profile="jarvis",
        url="",
        auto=True,
        live=False,
    )
    calls = []
    saved = ["password"]

    def route(r):
        name = r.request.url.split("/")[-1]
        if not name:
            return r.fulfill(path="tau_phone/index.html", content_type="text/html")
        result = {}
        if name == "state":
            result = dict(
                config=config,
                registration=2,
                busy=False,
                due=0,
                status="Bereit",
                saved=saved,
            )
        if name == "pipes":
            result = [dict(name="Test Assist", id="p", ready=True, preferred=True)]
        if name in ["dial", "save"]:
            calls.append(r.request.post_data_json)
        if name == "save":
            body = calls[-1]
            config.update({k: body[k] for k in config})
            if body["remove_pin"]:
                saved.remove("pin")
            if body["pin"]:
                saved.append("pin")
        r.fulfill(json=result)

    page.route("**/*", route)
    page.goto("http://localhost/ingress/test/")
    page.select_option("#delay", "720")
    page.click("#echo", timeout=4000)
    page.wait_for_timeout(150)
    assert calls[0]["delay"] == 720
    page.select_option("#mode", "trc")
    assert page.is_visible("#trc")
    page.select_option("#mode", "ha:p")
    page.check("#live")
    page.click("#save")
    page.wait_for_function(
        "document.querySelector('#notice').textContent.includes('Gespeichert')"
    )
    page.reload()
    page.wait_for_selector('#mode option[value="ha:p"]', state="attached")
    assert page.input_value("#mode") == "ha:p"
    assert page.is_checked("#live")
    assert page.is_enabled("#call")
    assert page.is_hidden("#removePin")
    assert page.locator("#target option").count() == 2
    page.select_option("#target", "other")
    page.select_option("#after", "hangup")
    n = len(calls)
    page.click("#call")
    assert len(calls) == n
    page.fill("#message", "Hallo")
    for mode in ("wait", "conversation", "hangup"):
        page.select_option("#after", mode)
        with page.expect_response("**/dial"):
            page.click("#call")
        assert calls[-1] == dict(
            user="other", echo=False, delay=0, after=mode, message="Hallo"
        )
    page.fill("#pin", "123456")
    page.click("#save")
    page.wait_for_timeout(200)
    assert calls[-1]["pipe"] == "p" and calls[-1]["mode"] == "assist"
    page.reload()
    page.wait_for_function(
        "document.querySelector('#mode').value=='ha:p' && !document.querySelector('#call').disabled"
    )
    page.check("#removePin")
    page.click("#save")
    page.wait_for_selector("#removePin", state="hidden", timeout=4000)
    assert calls[-1]["remove_pin"] and page.is_enabled("#call")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.click("#settings summary")
    page.click("#generate")
    assert len(page.input_value("#key")) == 64
    page.click("#reveal")
    assert page.get_attribute("#key", "type") == "text"
    assert not errors, errors
    print("UI OK")
    browser.close()
