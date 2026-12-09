# SAPLOGUARD — visual refinement notes

This pass responds to feedback on the previous dark dashboard. It changes frontend presentation and a small amount of display copy only.

## What changed

- Restored the original desktop UI scale of 1.3; mobile uses normal scale to avoid oversized content.
- Replaced the previous green-heavy palette with graphite surfaces, neutral text and a single blue accent. Green, amber and red remain for status meanings.
- Removed external Google Fonts and use one system font throughout. Monospaced text is limited to numeric readings.
- Removed the hero/marketing treatment, wide-tracked uppercase section labels and redundant helper copy from the Overview.
- Kept the four sensor metrics and made values, labels and buttons easier to read.
- Made the Environmental Status heading consistent with the other panels and removed the mismatched Active Profile badge.
- Updated chart colours and axes to match the new palette.
- Kept page navigation, API calls, charts, tables, hardware controls and backend behaviour intact.

## Verification

- `node --check` passed for frontend JavaScript files.
- Python compilation passed.
- CSS parsing passed for all frontend stylesheets.
- All nine HTML pages passed local asset-reference checks.
- Test suite: 85 passed, 2 failed. Both failures are the existing watering-controller acknowledgement tests; this pass did not change the watering controller.
- A visual Chromium screenshot could not be completed in this environment, so final appearance should still be checked in a normal browser at desktop and mobile sizes.
