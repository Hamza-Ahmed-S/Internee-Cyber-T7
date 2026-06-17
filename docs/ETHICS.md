# Ethics & rules of engagement

`phish-aware` is a **training** tool. Phishing simulations are powerful for awareness but
can erode trust or cause distress if run carelessly. These rules are non-negotiable.

## Principles

1. **Authorization first.** Never run a simulation without explicit, written sign-off from
   an accountable owner (e.g. Head of IT / Security). Record it in `authorization.yaml`.
   The toolkit refuses to launch otherwise.
2. **Scope discipline.** Only target recipient domains you are authorized to test. The
   authorization gate rejects any out-of-scope domain.
3. **No real credential capture, ever.** The bundled landing page is educational: the
   password field is not transmitted, GoPhish "Capture Passwords" stays **off**, and
   nothing sensitive is stored. We record only the *event* that a submit occurred.
4. **Teach, don't trap.** Templates contain spottable red flags and every recipient who
   interacts is immediately shown how they could have spotted it. The goal is learning,
   not a "gotcha".
5. **Protect people in the data.** Reports pseudonymize individuals (salted hash) and
   present aggregate metrics. Treat raw GoPhish data as confidential.
6. **No blame.** Communicate up front (via the post-click lesson and program comms) that
   no disciplinary action results from clicking. Punishment kills reporting culture.
7. **Proportionality.** Don't use themes that exploit genuinely sensitive events
   (bereavement, layoffs, medical). Keep lures plausible but not cruel.

## Before you launch — checklist

- [ ] Written authorization obtained and recorded in `authorization.yaml`
      (`authorized: true`, named approver, expiry, allowed domains).
- [ ] Recipient list is in scope and minimized to those who need the training.
- [ ] Landing page "Capture Passwords" is **off** in GoPhish.
- [ ] A debrief / training plan is ready for those who click or submit.
- [ ] Leadership and the helpdesk are aware (to handle reports/questions).

## After the simulation

- Share **aggregate** results and lessons; never single people out publicly.
- Deliver follow-up micro-training to clickers; re-test in ~30 days.
- Recognize and celebrate employees who **reported** the email.

## Legal note

Phishing simulation against systems or people you are not authorized to test may be
illegal. This tool is for use **only** within an organization that has authorized the
exercise, or in an explicitly sanctioned lab/CTF environment.
