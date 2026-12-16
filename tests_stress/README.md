# Stress tests

Not part of the normal test run. Used for the round-4 security stress test
(docs/security/AUDIT.md, section "Round 4"). Run from the repository root.

**Load test** (many tablets at once, big classes). Starts nothing itself: give it a hub.

    D=$(mktemp -d)
    uv run python tests_stress/load_test.py setup "$D"          # demo school + 10 classes of 80
    MASHAL_DATA_DIR="$D" MASHAL_SECRET_KEY=loadtest \
      uv run uvicorn mashal.main:create_app --factory --port 8077 &
    uv run python tests_stress/load_test.py run "$D" --tablets 40

Each tablet: teacher sign-in, opens the device for a class, pupil sign-in, then 5 rounds of
(sync of 200 answers + 50 events, library shelf, practice page). Five teachers open class
pages and reports at the same time. It prints the median, 95th percentile and worst time
per page, and every error. Expect no 5xx; a 503 means the hub queued writes for longer than
30 s (tablets keep their outbox and send it again).

**Fuzzer** (every route, odd input, as head teacher, pupil and nobody). Prints any 5xx.

    uv run python tests_stress/fuzz.py
