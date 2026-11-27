# CATCO Energy Solutions and the sales workflow

The public site was inspected by retrieving its homepage, stylesheet and form script on 25 November 2026. These observations describe the customer-facing experience. The site's private form dashboard, historical submissions, team roster and sales figures were outside the research scope. Research used read-only HTTP requests.

## Customers and services

CATCO plans, installs and supports solar, inverter and battery systems for homes and businesses in Kerala. The site offers a free site visit and estimate. Its published customer journey starts with a consultation about power use and the site, followed by equipment sizing and design, installation and testing, then ongoing maintenance. There is no online checkout in the published journey. [Company and customer journey](https://catcoenergy.in/#journey)

The header links to About, Products, Services, Why solar and Contact. The catalogue expands to show eight products. Buttons on product and service entries take visitors to the enquiry form with the corresponding interest selected. The site also offers a general enquiry option for visitors who need help choosing a system. [Product catalogue](https://catcoenergy.in/#products) · [Services](https://catcoenergy.in/#services)

| Public form group | Available choices |
| --- | --- |
| Solar products | On-Grid Solar, Off-Grid Solar, Hybrid Solar |
| Batteries and inverters | Lithium Batteries with Built-In Inverters, Lithium Batteries, Lead-Acid Batteries, Inverters for Backup, Automotive Batteries |
| Services | On-Grid Solar Solutions, Off-Grid Solar Solutions, Hybrid Solar Solutions, Power Backup Solutions |
| Undecided | Help me choose |

## How an enquiry reaches CATCO

The public form collects full name, email, phone, product or service interest, and message. All five are required. Its browser script validates the phone as 7–15 digits, accepts common phone punctuation, validates the email and posts URL-encoded fields to the same origin. The form declares Netlify Forms, uses the form name `catco-enquiry` and includes a `company-website` honeypot. A successful response clears the form and displays a receipt. Website form submissions, incoming phone calls and emails are distinct acquisition channels. The contact section lists +91 9747556002, +91 9744971042, info@catcoenergy.com and a Google Maps location in Kerala. [Contact form](https://catcoenergy.in/#contact) · [Submission handler](https://catcoenergy.in/form.js)

The repository's original root `index.html` represents a different site revision. Its `contact-enquiry` form requires a message, allows optional contact details, and opens a prefilled WhatsApp chat. An optional `data-crm-webhook` receives the fields before that handoff. The original `catco-crm.json` writes enquiries to an n8n Data Table. A submitted legacy form records intent to start a chat. Only the visitor knows whether they subsequently sent the message. Updating that local HTML alone cannot connect the currently published form.

The owner confirmed the deployed site uses Cloudflare. Netlify attributes in the HTML describe the form markup. Use the Cloudflare queue integration in this project for live delivery.

## CRM design implications

- Preserve the exact product or service interest and the visitor's original message. Sales staff can add company and site location during qualification because the public form does not collect them.
- Schedule site visits as follow-up activities. Link estimate discussions, proposals, sale value and installation or maintenance notes to the same contact.
- Treat a repeat enquiry as a new interaction on the existing contact. An existing maintenance customer may return for battery storage or a second property.
- Give the staff owner a link to the enquiry when it arrives. Keep customer-facing communication under staff review.
- Integrate the published form through its hosting account or a trusted server-side event handler. Authenticate the server-to-server handoff and preserve the provider's submission identifier for safe retries. Actual form delivery and downstream notifications need an end-to-end test on an authorized deployment.
- Use Indian rupees and Kerala's local business time, Asia/Kolkata, when presenting values and scheduling daily follow-ups. Territory allocation, internal close probabilities and commercial targets require company input.

## Visual identity

The current site uses Manrope, dark green `#073b32`, gold `#f0b429`, ink `#102420`, secondary text `#50625b`, borders `#cdd6cd` and paper `#f8f9f6`. Its imagery shows solar arrays and electrical installation work. The older local page uses brighter green and Poppins. The published stylesheet supplies the reference palette for the CRM. [Current brand styles](https://catcoenergy.in/styles.css)
