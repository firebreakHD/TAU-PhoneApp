from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path="/usr/bin/chromium", args=["--no-sandbox"]
    )
    page = browser.new_page(viewport={"width": 390, "height": 844})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    config = dict(
        contacts=[dict(name="Test", on=True, user="test")],
        mode="echo",
        pipe="",
        user="agent",
        profile="jarvis",
        url="",
        auto=True,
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
    page.click("#save")
    page.wait_for_function(
        "document.querySelector('#notice').textContent.includes('Gespeichert')"
    )
    page.reload()
    page.wait_for_selector('#mode option[value="ha:p"]', state="attached")
    assert page.input_value("#mode") == "ha:p"
    assert page.is_disabled("#call")
    page.fill("#pin", "123456")
    page.click("#save")
    page.wait_for_timeout(200)
    assert calls[-1]["pipe"] == "p" and calls[-1]["mode"] == "assist"
    page.reload()
    page.wait_for_function(
        "document.querySelector('#mode').value=='ha:p' && !document.querySelector('#call').disabled"
    )
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    assert not errors, errors
    print("UI OK")
    browser.close()
