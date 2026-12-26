import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import publish_qa as pub
RUN='MeridianQA-'+'a'*32
URL='https://github.com/Kwerd-u/meridian-modpack/issues/123'
TITLE='[Meridian QA] '+RUN
class Publish(unittest.TestCase):
    def fixture(self,d):
        (d/'run-id.txt').write_text(RUN)
        (d/'expected.json').write_text(json.dumps({'source_commit':'a'*40}))
        (d/'report.json').write_text(json.dumps({'status':'FAIL','automatic':'FAIL','quests_passed':319,'quests_expected':320,
            'failures':['grid expected wrong output','file C:\\Users\\example\\private.txt','ghp_SECRET']}))
    def test_recipe_recheck_label(self):
        b=pub.body({'status':'PASS','automatic':'PASS','scope':'RECIPES','quests_passed':0,'quests_expected':353,'recipes_passed':25,'recipes_expected':25},RUN,'a'*40)
        self.assertIn('Scope: RECIPE RECHECK',b);self.assertNotIn('| Квесты |',b)
        self.assertIn('Ручные ответы: NOT_RUN',b)
    def test_publishes_once(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);self.fixture(d)
            with patch('publish_qa.gh',side_effect=[json.dumps({'nameWithOwner':pub.REPO,'isPrivate':True}),'[]',URL]) as gh:
                self.assertEqual(pub.publish(d),URL)
                self.assertEqual(pub.publish(d),URL)
                self.assertEqual(gh.call_count,3)
            body=(d/'issue-body.md').read_text()
            self.assertNotIn('private.txt',body);self.assertNotIn('ghp_SECRET',body)
            self.assertIn('319',body)
    def test_public_repo_refused(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);self.fixture(d)
            public=json.dumps({'nameWithOwner':pub.REPO,'isPrivate':False})
            unsafe=json.dumps({'nameWithOwner':pub.REPORT_REPO,'isPrivate':False})
            with patch('publish_qa.gh',side_effect=[public,unsafe]) as gh:
                with self.assertRaises(RuntimeError):pub.publish(d)
                self.assertEqual(gh.call_count,2)
    def test_public_source_private_report_repo(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);self.fixture(d)
            public=json.dumps({'nameWithOwner':pub.REPO,'isPrivate':False})
            private=json.dumps({'nameWithOwner':pub.REPORT_REPO,'isPrivate':True})
            url='https://github.com/'+pub.REPORT_REPO+'/issues/123'
            with patch('publish_qa.gh',side_effect=[public,private,'[]',url]) as gh:
                self.assertEqual(pub.publish(d),url)
                self.assertEqual(gh.call_args.args[3],pub.REPORT_REPO)
            self.assertEqual(json.loads((d/'publication.json').read_text())['repo'],pub.REPORT_REPO)
    def test_uncertain_old_repo_not_redirected_after_publication(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);self.fixture(d)
            private=json.dumps({'nameWithOwner':pub.REPO,'isPrivate':True})
            with patch('publish_qa.gh',side_effect=[private,'[]',RuntimeError('timeout')]):
                with self.assertRaises(RuntimeError):pub.publish(d)
            public=json.dumps({'nameWithOwner':pub.REPO,'isPrivate':False})
            with patch('publish_qa.gh',return_value=public) as gh:
                with self.assertRaises(RuntimeError):pub.publish(d,True)
                self.assertEqual(gh.call_count,1)
    def test_uncertain_post_recovers_without_duplicate(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);self.fixture(d)
            repo=json.dumps({'nameWithOwner':pub.REPO,'isPrivate':True})
            with patch('publish_qa.gh',side_effect=[repo,'[]',RuntimeError('timeout')]):
                with self.assertRaises(RuntimeError):pub.publish(d)
            self.assertEqual(json.loads((d/'publication.json').read_text())['status'],'pending')
            with patch('publish_qa.gh',side_effect=[repo,'[]']) as gh:
                with self.assertRaises(RuntimeError):pub.publish(d)
                self.assertEqual(gh.call_count,2)
            with patch('publish_qa.gh',side_effect=[repo,json.dumps([{'title':TITLE,'url':URL}])]) as gh:
                self.assertEqual(pub.publish(d),URL);self.assertEqual(gh.call_count,2)
if __name__=='__main__':unittest.main()
