# Plan: migrate to the shared Button

1. Inventory: Button.tsx exists in src/components, src/features/checkout and src/features/admin. Importers: ParcelCard.tsx, PayNow.tsx, RefundPanel.tsx, TrackingTimeline.tsx.
2. Rename prop kind to variant and secondary to outline in src/components/Button.tsx, update Button.test.tsx.
3. Point every importer at the shared Button, one directory at a time, and delete the checkout and admin copies.
4. Run the test suite after each directory and fix failures before moving on.
