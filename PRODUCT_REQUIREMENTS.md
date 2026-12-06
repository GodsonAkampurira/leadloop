# LeadLoop — Product Requirements

**Version:** 0.3  
**Stage:** Learning MVP  
**Commercial objective:** Validate whether small service businesses will adopt and pay for a simple sales follow-up tool.

## Product hypothesis
Small service businesses receive enquiries through WhatsApp and social channels, then manage follow-up manually. Some opportunities may be lost because customer details, quotation status and the next follow-up action are not recorded consistently. This is a hypothesis to validate, not an established market statistic.

## Initial customer segment
- Web design and digital marketing agencies
- Freelance designers and developers
- Photography and video production businesses
- Event planners and other quotation-based service providers

## Core workflows
1. Capture a lead with contact details, requirement, source, estimated value and notes.
2. Move the lead through New, Contacted, Quotation Sent, Negotiation, Won or Lost.
3. Set a next follow-up date and identify overdue, due-today and upcoming actions.
4. Open WhatsApp with a prefilled follow-up message.
5. Review total leads, active opportunities, pipeline value and conversion rate.

## Technology and deployment
- Frontend: HTML, CSS and vanilla JavaScript.
- Backend: Python and FastAPI.
- Data access: SQLAlchemy.
- Local database: SQLite.
- Hosted database: Neon PostgreSQL.
- Hosting: Render web service.
- Source control: GitHub.
- Configuration: render.yaml Blueprint.
- Pilot access: shared HTTP Basic Auth credential provided as a Render environment variable.

## Out of scope
Individual user accounts, multi-business tenancy, role permissions, automatic WhatsApp messages, SMS/email/push notifications, accounting, payments, AI-generated sales messages and subscription billing.

## Pilot security limitations
The shared password protects the initial pilot, but it is not a substitute for individual accounts, tenant-level data isolation, authorization, audit trails, managed backups and data recovery. Use test data only. Do not onboard paying customers until these controls are built and verified.

## Commercial validation
Interview 15 business owners, recruit 5 pilot businesses and seek 2 paying customers. Test an initial UGX 20,000–40,000 monthly price hypothesis. Track lead entries, follow-up completion, weekly use, 30-day retention and willingness to pay. These are experiments, not claims of proven demand.

## Definition of MVP success
The product is technically functional when core lead, pipeline, follow-up and dashboard workflows pass automated tests and work in a browser. It is commercially promising only after target businesses use it repeatedly and demonstrate willingness to pay.