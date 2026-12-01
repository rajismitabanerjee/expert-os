import type { Domain, Tone, CaseResult } from "./types";

/* All names, plans and rules below are fictional demo content. */

export interface Passage { text: string; eli5?: string }
export interface Page { heading: string; paragraphs: Passage[][] }

interface Sample {
  label: string; name: string; reference: string; file: string; startPage: number; pageCount?: number;
  pages: Page[]; tones: [string, string, string, string];
  citations: CaseResult["citations"]; checklist: string[]; risk: string;
}

const letter = (to: string, subject: string, open: string, body: string, close: string, from: string) =>
  `${to}\n\nSubject: ${subject}\n\n${open}\n\n${body}\n\n${close}\n\n${from}`;

export const SAMPLES: Record<Domain, Sample> = {
  medical: {
    label: "Medical", name: "Sharma — MRI claim appeal", reference: "NH-48213", file: "denial-notice-NH48213.pdf", startPage: 3, pageCount: 5,
    pages: [
      { heading: "1. Notice of Adverse Determination", paragraphs: [
        [{ text: "Member: Ananya Sharma. Plan: Northbridge Health Select. Claim NH-48213 concerns a lumbar spine MRI performed on 14 September 2026." }],
        [{ text: "The preceding consultation was billed as " }, { text: "CPT 99213", eli5: "A standard office visit for an established patient — the billing code used for a routine consultation." }, { text: " by the treating physician." }],
        [{ text: "After review, the claim has been " }, { text: "denied as not medically necessary", eli5: "The insurer is saying it doesn't think you needed this scan, based on its own rules. You can disagree and show evidence." }, { text: " under the plan's imaging policy." }],
      ] },
      { heading: "2. Basis for Decision", paragraphs: [
        [{ text: "Plan policy requires " }, { text: "six weeks of conservative therapy", eli5: "Gentler treatment tried first, such as physiotherapy, exercises or medicine, before scans or surgery." }, { text: " before advanced imaging of the lumbar spine will be covered." }],
        [{ text: "The records submitted with this claim document four weeks of physiotherapy. No records of earlier treatment were received." }],
      ] },
      { heading: "3. Your Right to Appeal", paragraphs: [
        [{ text: "Section 4b states that the six-week requirement is waived where " }, { text: "progressive neurological deficit", eli5: "Nerve problems that are getting worse, like growing weakness or numbness in a leg." }, { text: " is documented by the treating physician." }],
        [{ text: "You may file an " }, { text: "internal appeal", eli5: "You ask the same insurer to look again, usually with new evidence." }, { text: " within 180 days of the date of this notice. Include any supporting clinical records." }],
      ] },
    ],
    citations: [
      { page: 4, text: "Plan policy requires six weeks of conservative therapy before advanced imaging of the lumbar spine will be covered." },
      { page: 5, text: "Section 4b states that the six-week requirement is waived where progressive neurological deficit is documented by the treating physician." },
    ],
    checklist: ["Attach the treating physician's note documenting worsening weakness", "Attach physiotherapy records", "Confirm claim number and date of service", "Sign and date the letter"],
    risk: "The adjuster might reject this because only four weeks of physiotherapy are on file. The appeal depends on the Section 4b waiver, so the physician's note must explicitly describe a progressive neurological deficit, with examination dates.",
    tones: [
      letter("Dear Northbridge Health Appeals Team,", "Request for reconsideration — Claim NH-48213", "I hope you are well. I am writing to kindly ask you to reconsider the decision on my lumbar spine MRI of 14 September 2026.", "I understand the plan usually asks for six weeks of conservative therapy. Section 4b, however, waives this where a progressive neurological deficit is documented. My physician observed worsening weakness, and I am enclosing the note and my therapy records for your review.", "I would be grateful if you could review the claim again. Thank you for your time and care.", "With kind regards,\nAnanya Sharma"),
      letter("Dear Northbridge Health Appeals Team,", "Appeal of adverse determination — Claim NH-48213", "I am appealing the denial of coverage for the lumbar spine MRI performed on 14 September 2026.", "The denial cites the six-week conservative therapy requirement. Section 4b waives that requirement where the treating physician documents a progressive neurological deficit. The enclosed physician's note and therapy records support application of this waiver.", "I request that the determination be reversed and the claim reprocessed. Please confirm receipt of this appeal in writing.", "Sincerely,\nAnanya Sharma"),
      letter("To the Northbridge Health Appeals Department:", "Formal appeal and demand for reversal — Claim NH-48213", "I formally dispute your denial of the lumbar spine MRI performed on 14 September 2026.", "Your reliance on the six-week therapy requirement overlooks Section 4b, which expressly waives it where a progressive neurological deficit is documented. The enclosed physician's note and therapy records are submitted in support of that waiver.", "Reverse the determination and reprocess the claim. If you uphold it, state in writing the clinical criteria applied and how Section 4b was assessed.", "Regards,\nAnanya Sharma"),
      letter("To the Northbridge Health Appeals Department:", "Demand for immediate reversal — Claim NH-48213", "Your denial of the 14 September 2026 lumbar spine MRI is disputed in full.", "Section 4b expressly waives the six-week requirement where a progressive neurological deficit is documented. The denial does not show that this waiver was considered. The enclosed physician's note and therapy records are submitted in support of it.", "Reverse this determination without delay and reprocess the claim. If you refuse, provide the written clinical criteria, the reviewer's credentials and your assessment under Section 4b. I reserve all further appeal rights.", "Regards,\nAnanya Sharma"),
    ],
  },
  tax: {
    label: "Tax", name: "Mehta — Penalty abatement", reference: "TX-7041", file: "penalty-notice-TX7041.pdf", startPage: 1,
    pages: [
      { heading: "1. Notice of Penalty", paragraphs: [
        [{ text: "Taxpayer: Rohan Mehta. Reference TX-7041. A late filing penalty has been " }, { text: "assessed", eli5: "The tax office has officially recorded that it thinks you owe this amount." }, { text: " for the 2025 tax year." }],
        [{ text: "The return was received 41 days after the filing deadline." }],
      ] },
      { heading: "2. Relief Provisions", paragraphs: [
        [{ text: "Rule 12(c) permits " }, { text: "abatement", eli5: "Reducing or cancelling a penalty." }, { text: " where the taxpayer shows " }, { text: "reasonable cause", eli5: "A genuine, serious reason you couldn't file on time even though you tried to be responsible." }, { text: " and filed promptly once the cause ended." }],
        [{ text: "A written request with supporting evidence must be submitted within 60 days of this notice." }],
      ] },
    ],
    citations: [{ page: 2, text: "Rule 12(c) permits abatement where the taxpayer shows reasonable cause and filed promptly once the cause ended." }],
    checklist: ["Attach hospital discharge summary", "Attach proof of filing date", "Verify the penalty reference", "Sign and date the request"],
    risk: "The officer might reject this because the return followed discharge by 19 days. Explain that gap with specific facts, or the filing may not count as prompt.",
    tones: [
      letter("Dear Tax Officer,", "Request for penalty relief — TX-7041", "I would like to respectfully request relief from the late filing penalty for 2025.", "I was hospitalised around the deadline and filed as soon as I reasonably could afterwards. I believe this falls within the reasonable cause provision in Rule 12(c).", "I would sincerely appreciate your consideration.", "With thanks,\nRohan Mehta"),
      letter("Dear Tax Officer,", "Request for abatement — TX-7041", "I request abatement of the late filing penalty assessed for the 2025 tax year.", "Hospitalisation prevented timely filing, and I filed after recovering. Rule 12(c) permits abatement for reasonable cause. Supporting records are enclosed.", "Please review the evidence and confirm your decision in writing.", "Sincerely,\nRohan Mehta"),
      letter("To the Assessing Officer:", "Formal application for abatement — TX-7041", "I formally apply for abatement of the 2025 late filing penalty.", "Documented hospitalisation constitutes reasonable cause under Rule 12(c). I filed after that cause ended, as the enclosed records show.", "Abate the penalty in full, or provide written reasons identifying which condition of Rule 12(c) is considered unmet.", "Regards,\nRohan Mehta"),
      letter("To the Assessing Officer:", "Demand for full abatement — TX-7041", "I contest the 2025 late filing penalty in full.", "My documented hospitalisation is reasonable cause under Rule 12(c), and the enclosed records show when I filed after it ended.", "Abate the penalty. Any refusal must state in writing which condition of Rule 12(c) is unmet and the evidence relied on. I reserve my right to appeal.", "Regards,\nRohan Mehta"),
    ],
  },
  tech: {
    label: "Tech", name: "Orbit Labs — SLA credit claim", reference: "SLA-332", file: "incident-report-SLA332.pdf", startPage: 1,
    pages: [
      { heading: "1. Incident Summary", paragraphs: [
        [{ text: "Customer: Orbit Labs. The hosted API was unavailable for 3 hours 12 minutes on 6 October 2026." }],
        [{ text: "The provider classifies part of this period as " }, { text: "scheduled maintenance", eli5: "Downtime announced in advance. It often doesn't count against the promised uptime." }, { text: "." }],
      ] },
      { heading: "2. Service Level Terms", paragraphs: [
        [{ text: "Clause 7.2 grants a " }, { text: "service credit", eli5: "A discount on your bill because the service didn't meet its promise." }, { text: " when monthly " }, { text: "uptime", eli5: "The share of time the service is actually working." }, { text: " falls below 99.9%." }],
        [{ text: "Maintenance is excluded only if announced at least 72 hours in advance. Claims are due within 30 days of month end." }],
      ] },
    ],
    citations: [{ page: 2, text: "Clause 7.2 grants a service credit when monthly uptime falls below 99.9%." }],
    checklist: ["Attach monitoring logs", "Attach the maintenance announcement with timestamp", "Confirm the contract number", "Authorised signatory approval"],
    risk: "The provider might reject this by arguing the maintenance window was properly announced. Verify the notice timestamp before relying on the 72-hour condition.",
    tones: [
      letter("Hello Support Team,", "Service credit request — SLA-332", "We hope you're doing well. We'd like to request a review of the 6 October outage.", "The API was unavailable for 3 hours 12 minutes, which appears to put monthly uptime below the 99.9% commitment in Clause 7.2. Our logs are attached.", "Could you review this and apply any credit due? Thank you.", "Best wishes,\nOrbit Labs"),
      letter("Dear Service Team,", "SLA credit claim — SLA-332", "We are claiming a service credit for the API outage of 6 October 2026.", "The 3 hour 12 minute outage places monthly uptime below the Clause 7.2 threshold of 99.9%. Please provide evidence of 72 hours' notice for any period you treat as maintenance.", "Kindly apply the credit and confirm in writing.", "Sincerely,\nOrbit Labs"),
      letter("To the Account Director:", "Formal SLA claim — SLA-332", "Orbit Labs formally claims the service credit due for the 6 October 2026 outage.", "Uptime fell below the Clause 7.2 commitment. No maintenance exclusion applies unless you can evidence 72 hours' advance notice.", "Apply the credit on the next invoice or set out your contractual basis for refusal.", "Regards,\nOrbit Labs"),
      letter("To the Account Director:", "Demand for SLA credit — SLA-332", "Orbit Labs requires the service credit owed for the 6 October 2026 outage.", "The outage breached the 99.9% commitment in Clause 7.2. Without proof of 72 hours' advance notice, no maintenance exclusion applies.", "Confirm the credit in writing before the next invoice. A refusal must identify its contractual basis. We reserve all rights under the agreement.", "Regards,\nOrbit Labs"),
    ],
  },
};

export const sampleResult = (d: Domain): CaseResult => ({
  domain: d, draft_letter: SAMPLES[d].tones[1], citations: SAMPLES[d].citations,
  checklist: SAMPLES[d].checklist, risk_check: SAMPLES[d].risk,
});
