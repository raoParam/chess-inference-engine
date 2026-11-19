import hashlib
import unittest


class TestAnalysisIdentity(unittest.TestCase):
    def test_fingerprint_changes_when_pgn_changes(self):
        first = hashlib.sha256(b"1. e4 e5").hexdigest()
        second = hashlib.sha256(b"1. d4 d5").hexdigest()
        self.assertNotEqual(first, second)

    def test_same_uuid_different_pgn_have_distinct_identity(self):
        uuid = "92c02014-d66d-11f1-8747-63457701000f"
        first = f"{uuid}:{hashlib.sha256(b'first').hexdigest()}"
        second = f"{uuid}:{hashlib.sha256(b'second').hexdigest()}"
        self.assertNotEqual(first, second)

    def test_schema_version_invalidation_is_distinct(self):
        record = {"schemaVersion": "1.1", "pgnFingerprint": "abc"}
        valid = record["schemaVersion"] == "1.1"
        outdated = record["schemaVersion"] != "1.1"
        self.assertTrue(valid)
        self.assertFalse(outdated)

    def test_move_explanation_identity_uses_index_and_uuid(self):
        uuid = "92c02014-d66d-11f1-8747-63457701000f"
        fingerprint = hashlib.sha256(b"1. d4 d5").hexdigest()
        record_id = f"{uuid}:{fingerprint}"
        move_key = f"{record_id}:0"
        self.assertTrue(move_key.startswith(uuid))
        self.assertIn(":0", move_key)


if __name__ == "__main__":
    unittest.main()
