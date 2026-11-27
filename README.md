# catcoenergysolutions
The contact form prepares a WhatsApp message. When its CRM webhook is configured, it first sends the enquiry to n8n. A CRM row records a form submission even if the visitor later closes WhatsApp without sending.

## Connect the CRM

1. In an n8n project with Data Tables, create a table named `Catco enquiries`. Add six String columns named `name`, `email`, `phone`, `message`, `stage`, and `followUpAt`.
2. Import `catco-crm.json` from file in the same project. Open **Save enquiry**, select the table, and confirm the six column mappings. Publish the workflow.
3. Copy the **Website enquiry** node's HTTPS Production URL into the empty `data-crm-webhook` attribute in `index.html` and deploy the site.
4. Submit a sample enquiry from the deployed form. Verify that WhatsApp opens and that the table contains the message, a `New` stage, and a UTC follow-up time 24 hours after submission.

The sales team can update the stage and follow-up time directly in the table. Each submission creates one enquiry. The form opens WhatsApp even if the CRM is unavailable. Direct WhatsApp links bypass the form.
