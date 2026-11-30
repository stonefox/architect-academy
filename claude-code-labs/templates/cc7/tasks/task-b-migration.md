# Task B: replace the in-house Button everywhere

Design wants every screen on the shared Button in src/components/Button.tsx.
Today there are three copies (src/components, src/features/checkout, src/features/admin) and several components import them.
The prop `kind` becomes `variant`, and "secondary" becomes "outline". Tests must keep passing.
In the real app this touches about 45 files.
