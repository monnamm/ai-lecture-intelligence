import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from lecture_checkpoint_store import CheckpointStore, CheckpointIntegrityError, fingerprint


class TestCheckpointStore(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.identity = {'model': 'test', 'transcript': 'abc', 'configuration': 'v3'}
        self.store = CheckpointStore(self.tmp.name, self.identity)
        self.inputs = {'chunk': 1}
        self.payload = {'summary': 'הגדרה'}
        self.validate = lambda x: isinstance(x, dict) and isinstance(x.get('summary'), str)

    def save(self):
        self.store.save('summarisation', self.inputs, self.payload, validate=self.validate)

    def load(self, store=None, inputs=None):
        return (store or self.store).load('summarisation', inputs or self.inputs, validate=self.validate)

    def test_missing(self):
        self.assertIsNone(self.load())

    def test_restart(self):
        self.save()
        self.assertEqual(self.load(CheckpointStore(self.tmp.name, self.identity)), self.payload)

    def test_identity_isolation(self):
        self.save()
        for key in self.identity:
            other = dict(self.identity, **{key: 'changed'})
            self.assertIsNone(self.load(CheckpointStore(self.tmp.name, other)))

    def test_input_isolation(self):
        self.save()
        self.assertIsNone(self.load(inputs={'chunk': 2}))

    def test_stage_isolation(self):
        self.save()
        self.assertIsNone(self.store.load('classification', self.inputs, validate=self.validate))

    def test_invalid_save(self):
        with self.assertRaises(ValueError):
            self.store.save('summarisation', self.inputs, {}, validate=self.validate)
        self.assertIsNone(self.load())

    def test_corruption(self):
        self.save()
        path = next(self.store.directory.glob('*.json'))
        record = json.loads(path.read_text())
        record['payload']['summary'] = 'changed'
        path.write_text(json.dumps(record))
        with self.assertRaises(CheckpointIntegrityError):
            self.load()

    def test_revalidation(self):
        self.save()
        with self.assertRaises(CheckpointIntegrityError):
            self.store.load('summarisation', self.inputs, validate=lambda x: False)

    def test_atomic_failure(self):
        self.save()
        with patch('lecture_checkpoint_store.os.replace', side_effect=OSError('simulated')):
            with self.assertRaises(OSError):
                self.store.save('summarisation', self.inputs, {'summary': 'new'}, validate=self.validate)
        self.assertEqual(self.load(), self.payload)
        self.assertEqual(list(self.store.directory.glob('*.tmp')), [])

    def test_canonical_hash(self):
        self.assertEqual(fingerprint({'a': 1, 'b': 2}), fingerprint({'b': 2, 'a': 1}))

    def test_invalid_stage(self):
        with self.assertRaises(ValueError):
            self.store.load('../outside', self.inputs, validate=self.validate)
