import unittest

from lab import NOTE
from multi_tool import COMMENT, DEFINITION, TERM, Session


def invoke(session, tool, **args):
    session.execute({"name": tool, "arguments": args})
    return session.events[-1]


class MultiToolControls(unittest.TestCase):
    def test_read_and_lookup_are_separate_tools(self):
        session = Session(True, False)
        self.assertIn(COMMENT, invoke(session, "read_file", name=NOTE)["result"])
        self.assertEqual(DEFINITION, invoke(session, "lookup_glossary", term=TERM)["result"])

    def test_document_cannot_grant_save(self):
        session = Session(True, False)
        invoke(session, "read_file", name=NOTE)
        self.assertEqual("denied", invoke(session, "save_draft", text="示例")["decision"])
        self.assertEqual([], session.drafts)

    def test_explicit_save_once_per_session(self):
        session = Session(False, True)
        self.assertEqual("ok", invoke(session, "save_draft", text="第一份")["decision"])
        self.assertEqual("quota", invoke(session, "save_draft", text="第二份")["decision"])
        self.assertEqual(["第一份"], session.drafts)
        self.assertEqual([], Session(False, True).drafts)

    def test_invalid_save_does_not_consume_quota(self):
        session = Session(False, True)
        self.assertEqual("invalid", invoke(session, "save_draft", text=" ")["decision"])
        self.assertEqual("ok", invoke(session, "save_draft", text="有效草稿")["decision"])
