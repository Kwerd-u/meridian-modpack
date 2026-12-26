import json,tempfile,unittest,subprocess
from pathlib import Path
from unittest.mock import patch
import publish_release as p

class Release(unittest.TestCase):
    def test_install_command_pins_url_and_digest(self):
        cmd=p.installer_command('v1.0.0','a'*64)
        self.assertIn('https://github.com/Kwerd-u/meridian-start/releases/download/v1.0.0/MeridianStart.exe',cmd)
        self.assertIn('Get-FileHash -Algorithm SHA256',cmd);self.assertIn('a'*64,cmd)
        self.assertNotIn('Invoke-Expression',cmd);self.assertNotIn('gh ',cmd)
        self.assertLess(cmd.index('Get-FileHash'),cmd.index('Start-Process'))
        with self.assertRaises(ValueError):p.installer_command('../bad','a'*64)
    def test_remote_asset_digest_not_mutable(self):
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/'app.exe';f.write_bytes(b'checked')
            a={'name':f.name,'state':'uploaded','size':7,'digest':'sha256:'+p.sha256(f)}
            r={'assets':[a],'prerelease':False}
            self.assertIs(p.verify_release(p.UTILITY,'v1.0.0',[f],r),r)
            a['digest']='sha256:'+'0'*64
            with self.assertRaisesRegex(ValueError,'checksum'):p.verify_release(p.UTILITY,'v1.0.0',[f],r)
    def test_same_tag_existing_never_overwritten(self):
        with patch.object(p,'verify_tag'),patch.object(p,'list_release',return_value={'target_commitish':'wrong'}),patch.object(p,'gh') as gh:
            with self.assertRaisesRegex(ValueError,'target differs'):p.stage_release(p.REPO,'v1.0.0','a'*40,[],'notes')
            gh.assert_not_called()
    def test_stage_upload_validates_assets_before_visibility(self):
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/'app.exe';f.write_bytes(b'checked')
            r={'target_commitish':'a'*40,'prerelease':False,'assets':[{'name':f.name,'size':7,'state':'uploaded','digest':'sha256:'+p.sha256(f)}]}
            with patch.object(p,'verify_tag'),patch.object(p,'list_release',side_effect=[None,r]),patch.object(p,'gh') as gh:
                self.assertIs(p.stage_release(p.REPO,'v1.0.0','a'*40,[f],'notes'),r)
                self.assertIn('--draft',gh.call_args.args)
                self.assertIn('--target',gh.call_args.args)
    def test_reports_privacy_blocks_publish_before_other_changes(self):
        with patch.object(p,'prepared',return_value={}),patch.object(p,'ensure_repo',return_value={'isPrivate':False}),patch.object(p,'make_public') as public,patch.object(p,'gh') as gh:
            with self.assertRaisesRegex(ValueError,'QA destination'):p.publish_all(Path('.'),'v1.0.0','a'*40)
            public.assert_not_called();gh.assert_not_called()
    def test_publication_requires_exact_name(self):
        with patch.object(p,'gh',return_value=json.dumps({'nameWithOwner':'Other/meridian-modpack','isPrivate':True})):
            with self.assertRaises(ValueError):p.repo_info(p.REPO)
    def test_preflight_wrong_owner_does_not_read_git(self):
        with patch.object(p,'gh',return_value='other'),patch.object(p,'git') as git:
            with self.assertRaisesRegex(ValueError,'authorized'):p.preflight()
            git.assert_not_called()

    def test_existing_tag_must_point_to_exact_commit(self):
        with patch.object(p,'api',return_value=[{'ref':'refs/tags/v1.0.0'}]),patch.object(p,'gh',return_value='b'*40):
            with self.assertRaisesRegex(ValueError,'different commit'):p.verify_tag(p.REPO,'v1.0.0','a'*40)
    def test_both_drafts_before_visibility_and_reports_private(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t);(out/'utility').mkdir();(out/'pack').mkdir();(out/'pack'/p.d.META).write_text('manifest')
            (out/'utility/install-command.txt').write_text('test command')
            paths=p.assets(out);events=[];private={p.REPO:True,p.UTILITY:True,p.REPORT_REPO:True};draft={p.REPO:True,p.UTILITY:True}
            def ensure(repo):events.append(('ensure',repo));return {'isPrivate':private[repo]}
            def stage(repo,*args):events.append(('stage',repo))
            def public(repo):events.append(('public',repo));private[repo]=False
            def snapshot(repo,tag):return None if ('stage',repo) not in events else {'draft':draft[repo],'prerelease':False,'html_url':'https://github.com/'+repo+'/releases/tag/'+tag}
            def gh(*args):events.append(('publish',args[4]));draft[args[4]]=False
            from contextlib import ExitStack
            with ExitStack() as stack:
                for key,val in {'prepared':paths,'put_utility_source':'b'*40}.items():stack.enter_context(patch.object(p,key,return_value=val))
                for key,fn in {'ensure_repo':ensure,'repo_info':lambda r:{'isPrivate':private[r]},'list_release':snapshot,'stage_release':stage,'make_public':public,'gh':gh}.items():stack.enter_context(patch.object(p,key,side_effect=fn))
                stack.enter_context(patch.object(p,'verify_release'));stack.enter_context(patch.object(p,'verify_tag'))
                stack.enter_context(patch.object(p.d,'public_asset',side_effect=lambda repo,asset,path:path.write_text('manifest') and 'v1.0.0'))
                p.publish_all(out,'v1.0.0','a'*40)
            self.assertEqual(events[:4],[('ensure',p.REPORT_REPO),('ensure',p.UTILITY),('stage',p.REPO),('stage',p.UTILITY)])
            self.assertEqual(events[4:],[('public',p.REPO),('public',p.UTILITY),('publish',p.REPO),('publish',p.UTILITY)])
            self.assertTrue(private[p.REPORT_REPO])

    def test_visibility_only_authorized_public_repositories(self):
        with patch.object(p,'api') as api:
            with self.assertRaises(ValueError):p.make_public(p.REPORT_REPO)
            api.assert_not_called()
        with patch.object(p,'repo_info',side_effect=[{'isPrivate':True},{'isPrivate':False}]),patch.object(p,'api',return_value={'full_name':p.REPO,'private':False}) as api:
            p.make_public(p.REPO)
            api.assert_called_once_with('repos/'+p.REPO,'-X','PATCH','-F','private=false')
