"""Private, content-addressed storage for validated lecture operations."""
import hashlib
import json
import os
import tempfile
from pathlib import Path


def fingerprint(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(',', ':'), allow_nan=False).encode('utf-8')
    return hashlib.sha256(data).hexdigest()


class CheckpointIntegrityError(ValueError):
    pass


class CheckpointStore:
    VERSION = 1
    STAGES = frozenset({'summarisation', 'classification', 'topic_grouping'})

    def __init__(self, root, identity):
        if not isinstance(identity, dict) or not identity:
            raise ValueError('A nonempty execution identity is required.')
        self.identity_hash = fingerprint(identity)
        self.directory = Path(root) / self.identity_hash
        self.directory.mkdir(parents=True, exist_ok=True, mode=0o700)

    def _key(self, stage, inputs):
        if stage not in self.STAGES:
            raise ValueError('Unsupported checkpoint stage.')
        return fingerprint({'version': self.VERSION, 'identity': self.identity_hash,
                            'stage': stage, 'inputs': inputs})

    def load(self, stage, inputs, *, validate):
        key = self._key(stage, inputs)
        path = self.directory / (key + '.json')
        try:
            raw = path.read_text(encoding='utf-8')
        except FileNotFoundError:
            return None
        try:
            record = json.loads(raw)
            payload = record['payload']
            if (record['version'] != self.VERSION or record['key'] != key
                    or record['payload_hash'] != fingerprint(payload)):
                raise ValueError('Fingerprint mismatch')
            if validate(payload) is not True:
                raise ValueError('Validation rejected checkpoint')
        except Exception as exc:
            raise CheckpointIntegrityError('Stored checkpoint failed validation.') from exc
        return payload

    def save(self, stage, inputs, payload, *, validate):
        key = self._key(stage, inputs)
        if payload is None or validate(payload) is not True:
            raise ValueError('Only validated non-null results may be saved.')
        record = {'version': self.VERSION, 'key': key, 'payload': payload,
                  'payload_hash': fingerprint(payload)}
        data = json.dumps(record, ensure_ascii=False, allow_nan=False).encode('utf-8')
        fd, name = tempfile.mkstemp(dir=self.directory, suffix='.tmp')
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(name, self.directory / (key + '.json'))
        finally:
            Path(name).unlink(missing_ok=True)
