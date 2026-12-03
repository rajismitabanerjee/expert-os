import Link from "next/link";
import {
  ArrowRight,
  BookOpen,
  Cpu,
  FileText,
  GitBranch,
  HeartPulse,
  Landmark,
  ListChecks,
  Quote,
  ShieldCheck,
} from "lucide-react";
import Logo from "../components/expertos/Logo";
import ShareExpertOS from "../components/expertos/ShareExpertOS";
import s from "./page.module.css";

const domains = [
  { title: "Medical", detail: "Claims and policy reviews", Icon: HeartPulse },
  { title: "Tax", detail: "Notices and supporting records", Icon: Landmark },
  { title: "Technology", detail: "Service agreements and issues", Icon: Cpu },
];

const steps = [
  {
    number: "01",
    title: "Bring both documents",
    detail: "Pair the rulebook with the case file so the relevant facts and rules can be reviewed together.",
    Icon: BookOpen,
  },
  {
    number: "02",
    title: "Follow the evidence",
    detail: "Inspect the draft, its page citations, risk notes, and the action checklist.",
    Icon: Quote,
  },
  {
    number: "03",
    title: "Make the decision",
    detail: "Review and edit the draft before approving it for export.",
    Icon: ShieldCheck,
  },
];

export default function HomePage() {
  return (
    <main className={s.page}>
      <link rel="stylesheet" precedence="default" href="https://fonts.googleapis.com/css2?family=Newsreader:ital,opsz,wght@0,6..72,400..600;1,6..72,400..500&family=Manrope:wght@400..700&display=swap" />
      <header className={s.header}>
        <Link className={s.brand} href="/" aria-label="ExpertOS home"><Logo /></Link>
        <nav className={s.nav} aria-label="Main navigation">
          <a href="#workflow">How it works</a>
          <a href="#domains">Domains</a>
        </nav>
        <div className={s.accountLinks}>
          <Link className={s.signIn} href="/sign-in">Sign in</Link>
          <Link className={s.headerCta} href="/workspace">Open workspace <ArrowRight size={15} /></Link>
        </div>
      </header>

      <section className={s.hero}>
        <div className={s.heroCopy}>
          <span className={s.eyebrow}><GitBranch size={14} /> ExpertOS <small className={s.sponsorTag}>A Bitsbee Tree project</small></span>
          <h1>Build a stronger response from the evidence up.</h1>
          <p>
            Bring the rules and the case together. Review a draft, trace its citations,
            consider risks, and decide what to do next in one focused workspace.
          </p>
          <div className={s.heroActions}>
            <Link className={s.primaryCta} href="/workspace">Open the workspace <ArrowRight size={16} /></Link>
            <a className={s.secondaryCta} href="#workflow">Explore the workflow</a>
          </div>
          <ShareExpertOS />
          <small className={s.honestNote}>
            Sample cases are available to explore. Real analysis of uploaded documents requires the backend connection.
          </small>
        </div>

        <figure className={s.treeCard} aria-label="The ExpertOS review tree: rules and case facts flow into a review with a draft, citations, and risk checks.">
          <figcaption className={s.treeCaption}>
            <div><span className={s.eyebrow}>THE REVIEW TREE</span><b>Two sources. One clear review.</b></div>
            <span className={s.treeTag}>Evidence-led</span>
          </figcaption>
          <div className={s.treeDiagram}>
            <div className={s.sourceRow}>
              <div className={s.sourceNode}>
                <BookOpen size={17} />
                <span><small>THE RULES</small><b>Policy or guidance</b></span>
              </div>
              <div className={s.sourceNode}>
                <FileText size={17} />
                <span><small>THE CASE</small><b>Facts and documents</b></span>
              </div>
            </div>
            <div className={s.treeHub}><GitBranch size={18} /><span><small>EXPERTOS REVIEW</small><b>Connect rules to facts</b></span></div>
            <div className={s.outputRow}>
              <div className={s.outputNode}><FileText size={17} /><b>Draft</b></div>
              <div className={s.outputNode}><Quote size={17} /><b>Citations</b></div>
              <div className={s.outputNode}><ShieldCheck size={17} /><b>Risk check</b></div>
            </div>
          </div>
          <div className={s.treeFooter}><ListChecks size={15} /><span>Review the action plan before you export.</span></div>
        </figure>
      </section>

      <section className={s.workflow} id="workflow">
        <div className={s.sectionHeading}>
          <span className={s.eyebrow}>A REVIEW YOU CAN FOLLOW</span>
          <h2>From source documents to a considered decision.</h2>
        </div>
        <div className={s.stepGrid}>
          {steps.map(({ number, title, detail, Icon }) => (
            <article className={s.stepCard} key={number}>
              <div className={s.stepTop}><span>{number}</span><Icon size={19} /></div>
              <h3>{title}</h3>
              <p>{detail}</p>
            </article>
          ))}
        </div>
      </section>

      <section className={s.domains} id="domains">
        <div>
          <span className={s.eyebrow}>ONE WORKSPACE, MULTIPLE DOMAINS</span>
          <h2>Start with the kind of case you need to review.</h2>
        </div>
        <div className={s.domainGrid}>
          {domains.map(({ title, detail, Icon }) => (
            <div className={s.domainCard} key={title}>
              <Icon size={19} />
              <span><b>{title}</b><small>{detail}</small></span>
            </div>
          ))}
        </div>
      </section>

      <footer className={s.footer}>
        <span>ExpertOS</span>
        <small className={s.footerSponsor}>A Bitsbee Tree project</small>
        <p>Sample content is fictional. Always review the source documents and generated work before relying on it.</p>
        <Link href="/sign-up">Create an account <ArrowRight size={14} /></Link>
      </footer>
    </main>
  );
}
