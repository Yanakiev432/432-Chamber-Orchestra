# Fundraiser activation checkpoint — 2026-12-18

## Verified live state

- Brevo original historical folder/list IDs and 7 lists / 10 required attributes:
  READY. API access from Lenovo works after owner authorized the IP.
- Sender inventory: HTTP 200, one sender, none from either project domain.
  Sender domain inventory: HTTP 200, zero domains. Do not activate welcome
  sequence or use a personal sender as a fallback.
- Tally: 3 existing drafts; no new forms needed. GET form confirms all
  original 9 fields per form, option payloads, consent required, and bilingual
  texts stored as safeHTMLSchema. Draft question endpoint currently returns
  no questions. This is not a published question-ID mapping.
- Draft title groups are separate from associated field groups. Structural
  correction and custom thank-you page patch returned HTTP 400; subsequent
  diagnostic call was blocked by the tool. A settings-only PATCH on expertise
  was accepted (partial submissions, owner/respondent notifications and
  save-for-later disabled). No equivalent confirmation for the other two.
  Do not assume the block update succeeded, retry through another tool, or
  publish drafts without renderer and submission validation.
- Brevo sender-domain registration request was blocked by the tool; no
  confirmed domain creation or DNS change.

## Intake contract (existing architecture; no additional CRM)

| Form | Existing draft ID | Original target | Operational handling |
| --- | --- | --- | --- |
| Expertise | o9B59b | 04 Time & Expertise | Review offer, contact the submitting person only if consent is valid and suppression checked |
| Host suggestion | Ge1qee | 05 Hosts / Venues | Review the suggestion; referrer is the only consented contact; referenced person is not a subscribed contact |
| Sponsor referral | OQPbQa | 02 Sponsor Prospects | Review potential prospect and whether a warm introduction is possible; no automatic deal, marketing contact or outreach to referred person |

The original contact consent covers reply about the specific submission.
It is not newsletter consent. Never add these respondents to 01 Listening
Circle, enroll them in welcome automation, or reset email blacklist flags
from a Tally response. Check Brevo Do Not Contact and email suppression
before any individual follow-up; unknown means hold. Keep separately
obtained marketing consent unchanged. Never infer consent from non-empty
text, membership, a referral, or an unchecked/absent field.

For low initial volume, use the existing Tally inbox as the intake source,
manual review and existing Brevo as the operational CRM. Optional native
Google Sheets backup only for approved private data; Notion contains
aggregate status, next actions and evidence references, not raw submissions.
No public webhook, new CRM, paid service or unrestricted new API token.
An automated bridge can follow verified real submission semantics, rather
than building against guessed draft IDs.

## Acceptance order

1. Use Tally editor preview for each existing form. Verify the 9 questions,
   required/optional behavior, visible labels, BG/EN privacy links,
   one explicit required unchecked consent checkbox, and correct thank-you
   message per original docs/tally-form-specs.md. Preserve form IDs.
2. Controlled publication and own test submission only after checks.
   Capture published question IDs and option IDs from the official API,
   compare with approved text, test invalid/incomplete submissions, verify
   no duplicate and no unauthorized contact/marketing enrollment.
   Do not add a public website CTA before its destination passes.
3. Brevo: configure foundation sender domain 432hz-foundation.com, verify
   official contact mailbox info@432hz-foundation.com, inspect existing
   DNS records before adding provider-provided verification/DKIM records.
   Never overwrite an existing DMARC policy, MX or SPF blindly. Domain
   authentication and sender verification must be proven in the account.
4. Native Brevo signup form for 01 Listening Circle: clear purpose,
   separate opt-in, double confirmation, bot protection, BG/EN language
   routing and unsubscribe/suppression test. Avoid unverified direct form
   POST endpoints. Use provider hosted URL once verified. Keep website
   mailto fallback until all gates pass.
5. Day 0/1/3/5/7 automation remains disabled until sender, double opt-in,
   unsubscribe, consent evidence and a controlled test contact pass.
6. Reconcile Tally form-specific input fields and approved CRM destination
   on a real test. Only then enable notification/sync. Idempotency key is
   provider form ID plus submission ID; duplicate no-op, conflicting payload
   held for review. Never copy untrusted submission text into executable
   commands, prompts with tool authority or public logs.

Official sources: https://developers.tally.so/api-reference/endpoint/forms/patch ;
https://tally.so/help/how-to-create-a-thank-you-page ;
https://tally.so/help/webhooks ; https://tally.so/help/google-sheets-integration ;
https://developers.brevo.com/reference/get-senders ;
https://developers.brevo.com/reference/get-domains ;
https://help.brevo.com/hc/en-us/articles/208771869-Create-a-sign-up-form-in-Brevo ;
https://help.brevo.com/hc/en-us/articles/208733449-Double-opt-in-DOI-What-it-is-and-how-to-track-user-sign-ups .

This checkpoint is an operational contract, not evidence that forms,
mail delivery, opt-in, webhook or a CRM sync are already live.
