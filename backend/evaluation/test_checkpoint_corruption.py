"""Offline pipeline checkpoint corruption and telemetry tests."""
import json
import tempfile
from pathlib import Path
from copy import deepcopy
from unittest.mock import patch

import lecture_pipeline
from lecture_checkpoint_recovery import CheckpointRecovery
from lecture_checkpoint_store import CheckpointIntegrityError, fingerprint
from evaluation.test_lecture_pipeline import PipelineTestCase


class TestCheckpointCorruption(PipelineTestCase):
    def setUp(self):
        super().setUp()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.start_patch(patch.dict('os.environ', {'LECTURE_CHECKPOINTS_ENABLED': '1'}))
        def isolated(**kwargs):
            return CheckpointRecovery(root=self.root, **kwargs)
        self.start_patch(patch.object(lecture_pipeline, 'CheckpointRecovery', side_effect=isolated))
        self.cold = self.run_pipeline()
        self.assertEqual(len(list(self.root.rglob('*.json'))), 6)
        for mock in (self.summarise, self.classify, self.generate):
            mock.reset_mock()
            mock.side_effect = AssertionError('Unexpected fresh AI operation')

    def checkpoint(self, stage):
        for path in sorted(self.root.rglob('*.json')):
            record = json.loads(path.read_text(encoding='utf-8'))
            payload = record['payload']
            actual = ('summarisation' if 'lecture_summary' in payload else
                      'topic_grouping' if 'sections' in payload else 'classification')
            if actual == stage:
                return path, record
        self.fail('Checkpoint not found: ' + stage)

    def reject(self, stage, mutate=None, *, invalid_json=False, rehash=True):
        path, record = self.checkpoint(stage)
        if invalid_json:
            path.write_text('{broken', encoding='utf-8')
        else:
            mutate(record)
            if rehash:
                record['payload_hash'] = fingerprint(record['payload'])
            path.write_text(json.dumps(record, ensure_ascii=False), encoding='utf-8')
        before = {p: p.read_bytes() for p in self.root.rglob('*.json')}
        pipeline_stage = {'summarisation': 'chunk_summarisation',
                          'classification': 'concept_classification',
                          'topic_grouping': 'topic_grouping'}[stage]
        error = self.assert_failure_stage(pipeline_stage)
        self.assertIsInstance(error.__cause__, CheckpointIntegrityError)
        for mock in (self.summarise, self.classify, self.generate):
            mock.assert_not_called()
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob('*.json')})

    def test_invalid_json(self):
        self.reject('summarisation', invalid_json=True)

    def test_payload_hash_mismatch(self):
        self.reject('summarisation', lambda r: r['payload'].update(lecture_summary='changed'), rehash=False)

    def test_wrong_checkpoint_version(self):
        self.reject('summarisation', lambda r: r.update(version=999))

    def test_wrong_checkpoint_key(self):
        self.reject('classification', lambda r: r.update(key='0' * 64))

    def test_invalid_summary_timestamp(self):
        self.reject('summarisation', lambda r: r['payload']['key_concepts'][0].update(timestamp='00:59:59'))

    def test_invalid_summary_schema(self):
        self.reject('summarisation', lambda r: r['payload'].update(key_concepts=[]))

    def test_invalid_classification_identity(self):
        self.reject('classification', lambda r: r['payload'].update(concept='unrelated concept'))

    def test_invalid_classification_label(self):
        self.reject('classification', lambda r: r['payload'].update(classification='invalid'))

    def test_invalid_evidence_timestamp(self):
        self.reject('classification', lambda r: r['payload'].update(evidence_timestamp='00:59:59'))

    def test_modified_grouped_concept(self):
        self.reject('topic_grouping', lambda r: r['payload']['sections'][0]['concepts'][0].update(explanation='modified explanation'))

    def test_wrong_grouping_model(self):
        self.reject('topic_grouping', lambda r: r['payload'].update(model='different-model'))

    def test_wrong_grouping_configuration(self):
        self.reject('topic_grouping', lambda r: r['payload'].update(configuration='v1_baseline'))

    def test_fallback_metadata(self):
        self.reject('topic_grouping', lambda r: r['payload']['production_metadata'].update(fallback_used=True))

    def test_wrong_section_count(self):
        self.reject('topic_grouping', lambda r: r['payload'].update(section_count=999))

    def test_cold_and_warm_telemetry(self):
        warm = self.run_pipeline()
        for guide, recovered in ((self.cold, False), (warm, True)):
            meta = guide['processing_metadata']
            recovery = meta['checkpoint_recovery']
            self.assertTrue(meta['cache_enabled'])
            self.assertTrue(recovery['enabled'])
            for stage, expected in [('summarisation', 2), ('classification', 3), ('topic_grouping', 1)]:
                self.assertEqual(meta[stage + '_operations'], expected)
                self.assertEqual(recovery['stages'][stage], {
                    'recovered': expected if recovered else 0,
                    'executed': 0 if recovered else expected,
                    'saved': 0 if recovered else expected})
            self.assertEqual(recovery['total_recovered'], 6 if recovered else 0)
            self.assertEqual(recovery['total_executed'], 0 if recovered else 6)
            self.assertEqual(recovery['total_saved'], 0 if recovered else 6)
            retry = meta['retry_telemetry']
            for key in ('operations_started', 'operation_attempts', 'successful_operations'):
                self.assertEqual(retry[key], 0 if recovered else 3)
            self.assertEqual(retry['retry_count'], 0)
            self.assertIsNone(retry['actual_provider_requests'])
        self.assertEqual(self.cold['sections'], warm['sections'])
        self.assertEqual(self.cold['validation'], warm['validation'])
        self.assertEqual(self.cold['processing_metadata']['checkpoint_recovery']['execution_fingerprint'],
                         warm['processing_metadata']['checkpoint_recovery']['execution_fingerprint'])
        for mock in (self.summarise, self.classify, self.generate):
            mock.assert_not_called()
