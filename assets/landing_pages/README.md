# Landing pages

`awareness_training.html` is a **training-on-submit** landing page. It shows a decoy login,
then — the instant the recipient submits — replaces it with an educational panel explaining
how to spot the phish.

## Safety rules (important)

When importing this page into GoPhish:

- **Leave "Capture Submitted Data" optional and "Capture Passwords" OFF.** The password field
  in the HTML has no `name` attribute, so even with capture on, no password leaves the browser.
  We only need the *submit event* for reporting, which GoPhish records from the form POST.
- The page never writes credentials anywhere. The JavaScript clears the password field on submit.
- Keep the "this was a test, no action will be taken" reassurance — it is essential for a
  healthy security culture and for keeping the exercise ethical.
