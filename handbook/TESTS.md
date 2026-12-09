# Demo verification and acceptance
The examples below are fictional, not Shopee performance or policies.
1. Happy path: valid PPTX, question “Should we scale the Live campaign?”, choose Reviewer A. Slide 4 says “Nov 2026 Live average daily orders: 1,120, +12% YoY. Double the subsidy budget.” Seed Live Nov 2025 1,000; Nov 2026 1,120. Expect numeric match/+12.0%; top finding questions incrementality or net economics and requests evidence; row shows upload/review times; open drawer.
2. Mismatch: change the slide to +22% on the same evidence. Show declared +22%, computed +12%, mismatch. Ask for correction, not generic style polish.
3. Missing coverage: keep same period but only provide Platform rows, or put the figure in an image. Do not substitute scopes or infer values. Label unverified and say why. Prior zero also has no YoY.
4. Quality: valid title-only and blank-slide deck both get one actionable decision/story question, without invented reference. Corrupt .pptx gets an invalid-file state. A strong deck can get fewer than ten unique findings. Each usable finding identifies evidence and decision impact; missing aspect uses “Belum dibahas.”
5. Feedback loop: save “Ask whether Live gained at Video’s expense” for A. Verify a new A deck receives that note; a B deck does not. AI questions never automatically show up as human notes. Drawer clearly separates both. Verify server-side scope, not just dropdown options.
6. Failure recovery: stub provider success and timeout. Reload History; no duplicate deck on Retry. Demo fixture prominently labeled; it tests transport/UI, not model intelligence. Run one live synthetic deck if API permission/key/network exists and have someone judge whether top three would change a decision. Label untested if unavailable.
7. Keyboard check: open drawer, close with Escape, focus returns; History remains readable; one or two findings only until Show more.
## 90-second demo
Upload known synthetic PPTX -> +12% validated -> open first critical finding “Would scale add orders or shift channels?” -> Save Feedback -> upload second deck for same reviewer -> show preference is used without attributing the AI’s words to the reviewer. Keep a labeled replay or screenshots if network is down.

8. Native chart: build a second fixture with a PowerPoint-native bar or line chart, no image. Validate both November categories, values 1000 and 1120, exact scope, and +12% YoY. An unsupported chart must surface a warning rather than a guessed value.
