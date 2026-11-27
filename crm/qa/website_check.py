"""Submit one labelled test through CATCO's deployed form and print its receipt ID."""
import argparse
from urllib.parse import parse_qs, urlparse
from playwright.sync_api import sync_playwright

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("site_url")
args=parser.parse_args()
with sync_playwright() as p:
    browser=p.chromium.launch(channel="msedge",headless=True)
    page=browser.new_page()
    page.goto(args.site_url,wait_until="domcontentloaded")
    form=page.locator("#catco-enquiry")
    form.locator('[name="name"]').fill("CATCO integration check (test)")
    form.locator('[name="email"]').fill("catco-integration-check@example.invalid")
    form.locator('[name="phone"]').fill("0000000000")
    form.locator('[name="interest"]').select_option(label="Help me choose")
    form.locator('[name="message"]').fill("Synthetic browser verification of the CRM intake. No customer contact requested.")
    with page.expect_response(lambda r:urlparse(r.url).path=="/api/enquiries" and r.request.method=="POST") as receipt:
        form.get_by_role("button",name="Submit Enquiry").click()
    response=receipt.value
    assert response.ok and response.json()["received"] is True
    form.get_by_text("Thank you. Your enquiry has been submitted.",exact=True).wait_for()
    print(parse_qs(response.request.post_data)["submission_id"][0])
    browser.close()
