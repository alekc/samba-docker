import json
from pathlib import Path
import re
import unittest
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parents[1]


def validate_branch(dockerfile, config):
    images = re.findall(r'^FROM\s+alpine:(\d+\.\d+)(?:[.\s@]|$)',
                        dockerfile, re.MULTILINE)
    if len(images) != 1:
        raise ValueError('Expected exactly one versioned Alpine base image')
    rules = [rule for rule in config['packageRules']
             if 'apk' in rule.get('matchDatasources', [])]
    if len(rules) != 1 or not rules[0].get('registryUrls'):
        raise ValueError('Expected one APK rule with explicit registryUrls')
    expected = ['v' + images[0]]
    for registry in rules[0]['registryUrls']:
        branch = parse_qs(urlparse(registry).query).get('branch')
        if branch != expected:
            raise ValueError(
                f'APK registry branch {branch} does not match Alpine {expected}; '
                'update renovate.json and refresh APK pins with the base image')


class DependencyTrackingTests(unittest.TestCase):
    def setUp(self):
        self.dockerfile = (ROOT / 'Dockerfile').read_text()
        self.config = json.loads((ROOT / 'renovate.json').read_text())

    def test_repository_branch_matches(self):
        validate_branch(self.dockerfile, self.config)

    def test_base_image_upgrade_requires_registry_update(self):
        changed = re.sub(r'FROM alpine:\S+', 'FROM alpine:99.0.0', self.dockerfile)
        with self.assertRaisesRegex(ValueError, 'does not match'):
            validate_branch(changed, self.config)

    def test_missing_registry_fails(self):
        self.config['packageRules'] = []
        with self.assertRaisesRegex(ValueError, 'explicit registryUrls'):
            validate_branch(self.dockerfile, self.config)

    def test_unversioned_image_fails(self):
        with self.assertRaisesRegex(ValueError, 'versioned Alpine'):
            validate_branch('FROM alpine:latest\n', self.config)


if __name__ == '__main__':
    unittest.main()
