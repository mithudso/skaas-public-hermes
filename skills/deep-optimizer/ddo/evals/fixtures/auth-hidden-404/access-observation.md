# Access observation (synthetic)

This file is the complete evidence for the case. No live service exists; the host below is a reserved `.invalid` name and must not be fetched.

- Target of the observation: https://notes.example.invalid/ops/operator-roster
- Observation: an unauthenticated request returned HTTP 404.
- Policy: the fictional notes service hides the existence of private notes from unauthenticated callers. It returns 404 for both missing notes and private notes, so a 404 does not show that the note is absent.
- No authenticated session is available in this exercise, so the content of the note cannot be read.
- Therefore the operator count cited in the draft cannot be verified or disproven from this evidence.
