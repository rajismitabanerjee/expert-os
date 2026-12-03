import { ClerkLoaded, ClerkLoading, SignIn } from "@clerk/nextjs";
import { Suspense } from "react";
import styles from "../../auth.module.css";

export default function SignInPage() {
  return (
    <main className={styles.page}>
      <aside className={styles.brandPanel}>
        <p className={styles.brandName}>ExpertOS <span className={styles.brandSponsor}>A Bitsbee Tree project</span></p>
        <div className={styles.brandCopy}>
          <p className={styles.eyebrow}>THE EXPERTOS WORKSPACE</p>
          <h1>Build a stronger response from the evidence up.</h1>
          <p>
            Review documents, trace citations, and make considered decisions
            in one focused workspace.
          </p>
        </div>
        <p className={styles.brandFooter}>Evidence-led review. Human decision.</p>
      </aside>

      <section className={styles.authPanel} aria-label="Sign in">
        <div className={styles.authContent}>
          <ClerkLoading>
            <div className={styles.authLoading} role="status">Loading secure sign in…</div>
          </ClerkLoading>
          <ClerkLoaded>
            <Suspense fallback={<div className={styles.authLoading} role="status">Loading secure sign in…</div>}>
              <SignIn
                appearance={{
                  elements: {
                    rootBox: styles.clerkRoot,
                    cardBox: styles.clerkCardBox,
                    card: styles.clerkCard,
                  },
                }}
              />
            </Suspense>
          </ClerkLoaded>
        </div>
      </section>
    </main>
  );
}
