import time
from playwright.sync_api import sync_playwright

USERNAME = "unidad.innovacion@pucese.edu.ec"
PASSWORD = "Un1d4d.2024"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()
    page.goto("https://moodle.pucese.edu.ec/login/index.php")
    
    try:
        page.wait_for_selector("a:has-text('Microsoft')", state="visible", timeout=10000)
        page.locator("a:has-text('Microsoft')").first.click()
    except:
        page.locator("a[href*='auth/oauth2/login.php']").first.click()
        
    page.wait_for_url("**/login.microsoftonline.com/**", timeout=15000)
    
    page.wait_for_selector("input[name='loginfmt']", state="visible", timeout=15000)
    page.locator("input[name='loginfmt']").click()
    page.locator("input[name='loginfmt']").clear()
    time.sleep(0.5)
    page.type("input[name='loginfmt']", USERNAME, delay=50)
    page.locator("input[type='submit']").click()
    
    time.sleep(1.5)
    page.locator("input[name='passwd']").click()
    page.locator("input[name='passwd']").clear()
    page.type("input[name='passwd']", PASSWORD, delay=50)
    page.locator("input[type='submit']").click()
    
    try:
        page.wait_for_selector("input[id='idSIButton9']", state="visible", timeout=5000)
        page.locator("input[id='idSIButton9']").click()
    except:
        pass

    page.wait_for_url("**/my/**", timeout=15000)
    
    for course_id in ["883", "926", "1054"]: # 14609 (cat=4), 14653 (cat=1), 14681 (user says cat=4 but script found 1)
        print(f"\\n--- Checking Grader Report {course_id} ---")
        grader_url = f"https://moodle.pucese.edu.ec/grade/report/grader/index.php?id={course_id}"
        page.goto(grader_url)
        try:
            page.wait_for_selector("table#user-grades", timeout=10000)
        except:
            pass
        
        time.sleep(1)
        
        # In grader report, categories often have specific classes or elements.
        headers = page.locator("th.category").count()
        print(f"Number of th.category elements: {headers}")
        
        # Grab text of headers to see if it's the root course or partials
        cats = page.locator("th.category")
        for i in range(cats.count()):
            print(f" Cat {i}: {cats.nth(i).inner_text().strip()}")
            
        page.screenshot(path=f"debug_grader_{course_id}.png")

    browser.close()
