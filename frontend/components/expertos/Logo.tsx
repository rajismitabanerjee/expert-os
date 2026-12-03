import s from "../../app/workspace/workspace.module.css";

/** Mark: a folded document whose three rules form an "E". */
export default function Logo() {
  return (
    <span className={s.logo}>
      <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
        <path d="M6 2h15l7 7v18a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V5a3 3 0 0 1 3-3Z" fill="#f6f3ec" />
        <path d="M21 2l7 7h-5a2 2 0 0 1-2-2V2Z" fill="#8f7ee0" />
        <path d="M9 11h8M9 17h12M9 23h12M10 11v12" stroke="#101a33" strokeWidth="2.4" strokeLinecap="round" />
      </svg>
      <span>Expert<em>OS</em></span>
    </span>
  );
}
