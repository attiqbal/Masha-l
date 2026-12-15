"""The optional AI layer. It runs open-weight models on the hub itself and does one thing in
year one: it DRAFTS practice items for teachers. Rules (docs/DESIGN.md, tested in
tests/ai/test_ai_release.py):

- Off unless MASHAL_AI_ENABLED is set, a local model is configured, and the feature's release
  test has passed on this hub with this model.
- It only talks to a model server on this computer (127.0.0.1); no request leaves the hub.
- Its output enters the content workflow as a draft through mashal.core.content.create_item
  with Actor.ai(). Two teachers must approve it before any pupil sees it.
- It never scores, ranks or labels a child, never reads pupil records or recordings, and never
  submits, approves, publishes or retires anything.
- When it is off, slow or failing, teachers write by hand and every page still works.
"""
