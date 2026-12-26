import hashlib,json,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import distribution as d

H=lambda data:hashlib.sha512(data).hexdigest()
class DistributionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.game=self.root/'game';(self.game/'mods').mkdir(parents=True);self.stage=self.root/'stage';self.stage.mkdir();self.z=self.root/'bundle.zip'
    def tearDown(self):self.tmp.cleanup()
    def manifest(self,version='1.0.0',extra=None):
        files={'mods/'+d.OWN:b'own','config/ftbquests/quests/chapters/meridian_1.snbt':version.encode(),d.SCRIPT:b'js','resourcepacks/Meridian-RU/pack.mcmeta':b'{}',**(extra or {})}
        with zipfile.ZipFile(self.z,'w') as z:
            for k,v in files.items():z.writestr(k,v)
        return {'schema':1,'tag':'v'+version,'commit':'a'*40,'minecraft':'1.21.1','neoforge':'21.1.268','payload_sha512':d.sha(self.z),'files':{k:H(v) for k,v in files.items()},'mods':{d.OWN:{'source':'pack/Meridian.java','sha512':H(b'own')}},'server_mods':[d.OWN]}
    def test_update_and_preserve(self):
        m=self.manifest(extra={'resourcepacks/Meridian-RU/old.txt':b'old'});s=self.game/'saves/world';s.mkdir(parents=True);(s/'level.dat').write_bytes(b'world');(self.game/'options.txt').write_text('key=personal');self.assertEqual(d.update_files(self.game,m,self.stage,self.z),5);self.assertEqual(d.update_files(self.game,m,self.stage),0)
        m=self.manifest('1.0.1');self.assertEqual(d.update_files(self.game,m,self.stage,self.z),2);self.assertFalse((self.game/'resourcepacks/Meridian-RU/old.txt').exists());self.assertEqual((s/'level.dat').read_bytes(),b'world');self.assertEqual((self.game/'options.txt').read_text(),'key=personal');self.assertEqual(d.read_state(self.game)['tag'],'v1.0.1')
    def test_bad_zip_no_mutation(self):
        m=self.manifest();self.z.write_bytes(b'bad');with_error=lambda:d.update_files(self.game,m,self.stage,self.z)
        with self.assertRaises(ValueError):with_error()
        self.assertFalse((self.game/'mods'/d.OWN).exists())
    def test_unknown_jar(self):
        m=self.manifest();(self.game/'mods'/'extra.jar').write_bytes(b'unknown')
        with self.assertRaisesRegex(ValueError,'Unexpected JARs'):d.update_files(self.game,m,self.stage,self.z)
    def test_download_failure_preserves(self):
        m=self.manifest();d.update_files(self.game,m,self.stage,self.z);m=self.manifest('1.0.1');m['mods']['new.jar']={'sha512':H(b'new'),'source':'https://modrinth.com/mod/123/version/456'}
        with patch.object(d,'fetch_mod',side_effect=ValueError('network')):
            with self.assertRaises(ValueError):d.update_files(self.game,m,self.stage,self.z)
        self.assertEqual(d.read_state(self.game)['tag'],'v1.0.0')
    def test_private_guard(self):
        with patch.object(d,'run',return_value=json.dumps({'nameWithOwner':d.DEFAULT_REPO,'isPrivate':False})):
            with self.assertRaises(ValueError):d.private(d.DEFAULT_REPO)
        with self.assertRaises(ValueError):d.private('Kwerd-u/meridian-modpack')
    def test_unsafe(self):
        for path in ('../saves/a','/foo','config/ftbquests/quests/../a.snbt','mods/CON.jar','x/a:stream','x/a?.jar'):
            with self.assertRaises(ValueError):d.safe_path(path)
    def test_rollback(self):
        m=self.manifest();d.update_files(self.game,m,self.stage,self.z);m=self.manifest('1.0.1',extra={'resourcepacks/Meridian-RU/new.txt':b'x'});orig=d.write
        def fail(path,data):
            if path==self.game/'resourcepacks/Meridian-RU/new.txt':raise OSError('disk')
            orig(path,data)
        with patch.object(d,'write',side_effect=fail):
            with self.assertRaises(OSError):d.update_files(self.game,m,self.stage,self.z)
        self.assertEqual(d.read_state(self.game)['tag'],'v1.0.0');self.assertEqual((self.game/'config/ftbquests/quests/chapters/meridian_1.snbt').read_bytes(),b'1.0.0')
    def test_server(self):
        m=self.manifest();self.assertEqual(d.update_files(self.game,m,self.stage,self.z,'server'),3);self.assertFalse((self.game/'resourcepacks').exists())
        m['server_mods']=None
        with self.assertRaises(ValueError):d.update_files(self.game,m,self.stage,self.z,'server')
    def test_lock(self):
        p=d.lock(self.game)
        with self.assertRaises(FileExistsError):d.lock(self.game)
        p.rmdir()
    def test_same_tag_mutation_and_downgrade(self):
        m=self.manifest('1.0.1');d.update_files(self.game,m,self.stage,self.z);new=self.manifest('1.0.0')
        with self.assertRaisesRegex(ValueError,'downgrade'):d.update_files(self.game,new,self.stage,self.z)
        changed=self.manifest('1.0.1',extra={'resourcepacks/Meridian-RU/changed.txt':b'changed'})
        with self.assertRaisesRegex(ValueError,'changed assets'):d.update_files(self.game,changed,self.stage,self.z)
    def test_setup_preferences(self):
        (self.game/'options.txt').write_text('key_key.jump:key.keyboard.space\nresourcePacks:["other"]\nlang:en_us\n');d.configure_ru(self.game);s=(self.game/'options.txt').read_text();self.assertIn('key_key.jump:key.keyboard.space',s);self.assertIn('lang:ru_ru',s);self.assertIn('"other"',s);self.assertIn('file/Meridian-RU',s)
        data=json.loads((self.game/'config/inventoryprofilesnext/inventoryprofiles.json').read_text());self.assertFalse(data['AutoRefillSettings']['auto_refill_enable_indicator_icons']['value'])
    def test_missing_curseforge_preflight(self):
        m=self.manifest();m['mods']['new.jar']={'sha512':H(b'x'),'source':'https://www.curseforge.com/minecraft/mc-mods/foo/files/123'}
        with patch.object(d,'fetch_mod') as fetch:
            with self.assertRaisesRegex(ValueError,'CurseForge'):d.update_files(self.game,m,self.stage,self.z)
            fetch.assert_not_called();self.assertFalse((self.game/'mods'/d.OWN).exists())
    def test_prelaunch_update_entry_point(self):
        m=self.manifest();calls=[]
        def fake(*args):
            calls.append(args)
            if args[:2]==('gh','repo'):return json.dumps({'nameWithOwner':'Kwerd-u/meridian-distribution','isPrivate':True})
            if args[:3]==('gh','release','view'):return json.dumps({'tagName':m['tag'],'isDraft':False,'isPrerelease':False})
            if args[:3]==('gh','release','download'):
                self.assertEqual(args[3],m['tag']);path=Path(args[-1])/args[args.index('--pattern')+1]
                if path.name==d.META:path.write_text(json.dumps(m))
                else:path.write_bytes(self.z.read_bytes())
                return ''
            raise AssertionError(args)
        with patch.object(d,'run',side_effect=fake):d.update(self.game,'Kwerd-u/meridian-distribution',channel='private');d.update(self.game,'Kwerd-u/meridian-distribution',channel='private')
        self.assertEqual(sum(d.PAYLOAD in a for a in calls),1);self.assertEqual(d.read_state(self.game)['tag'],m['tag'])
    def test_build_only_managed_payload(self):
        root=self.root/'source';root.mkdir();(root/'pack').mkdir();(root/'resourcepacks/Meridian-RU').mkdir(parents=True);(root/'resourcepacks/Meridian-RU/pack.mcmeta').write_text('{}');(root/'config/ftbquests/quests').mkdir(parents=True);(root/'config/ftbquests/quests/data.snbt').write_text('{}');(root/'saves').mkdir();(root/'saves/private.dat').write_bytes(b'private');(self.game/'mods'/d.OWN).write_bytes(b'own');(self.game/'mods'/'third.jar').write_bytes(b'third');(root/'pack/mods.csv').write_text('Файл;Источник;SHA-512\n'+d.OWN+';pack/Meridian.java;'+H(b'own')+'\nthird.jar;https://modrinth.com/mod/123/version/456;'+H(b'third')+'\n',encoding='utf-8-sig')
        def git(*args):
            if 'status' in args:return ''
            if 'rev-parse' in args:return 'a'*40
            if 'ls-files' in args:return 'resourcepacks/Meridian-RU/pack.mcmeta\x00config/ftbquests/quests/data.snbt\x00'
            raise AssertionError(args)
        out=self.root/'out'
        with patch.object(d,'ROOT',root),patch.object(d,'run',side_effect=git),patch('qa.verify_offline'),patch('qa.recipe_fixes',return_value={}),patch('qa.expert_recipes',return_value={'remove':[]}):d.build(self.game,out,'v1.0.0')
        with zipfile.ZipFile(out/d.PAYLOAD) as z:self.assertEqual(set(z.namelist()),{'resourcepacks/Meridian-RU/pack.mcmeta','config/ftbquests/quests/data.snbt',d.SCRIPT,'mods/'+d.OWN})
        m=json.loads((out/d.META).read_bytes());self.assertEqual(m['mods']['third.jar']['sha512'],H(b'third'))
        with zipfile.ZipFile(out/'meridian-bootstrap.zip') as z:
            self.assertIn(b'distribution.py" gui',z.read('install.cmd'));self.assertIn(b'distribution.py" setup',z.read('setup-hook.cmd'))
    def test_profile_version(self):
        instance=self.root/'instance';instance.mkdir();path=instance/'mmc-pack.json';path.write_text(json.dumps({'components':[{'uid':'net.minecraft','version':'1.21.1'},{'uid':'net.neoforged','version':'21.1.268'}]}));d.profile_version(instance)
        path.write_text(json.dumps({'components':[{'uid':'net.minecraft','version':'1.21.1'}]}))
        with self.assertRaises(ValueError):d.profile_version(instance)
    def test_public_prelaunch_without_gh(self):
        m=self.manifest();calls=[]
        def download(repo,asset,path,tag=None):
            calls.append((repo,asset,tag))
            if asset==d.META:path.write_text(json.dumps(m));return m['tag']
            path.write_bytes(self.z.read_bytes());return tag
        with patch.object(d,'public_asset',side_effect=download),patch.object(d,'run',side_effect=AssertionError('gh must never run')):
            d.update(self.game,d.DEFAULT_REPO);d.update(self.game,d.DEFAULT_REPO)
        self.assertEqual(calls,[(d.DEFAULT_REPO,d.META,None),(d.DEFAULT_REPO,d.PAYLOAD,m['tag']),(d.DEFAULT_REPO,d.META,None)])
    def test_public_manifest_tag_mismatch_no_update(self):
        m=self.manifest()
        def download(repo,asset,path,tag=None):path.write_text(json.dumps(m));return 'v2.0.0'
        with patch.object(d,'public_asset',side_effect=download):
            with self.assertRaisesRegex(ValueError,'Manifest tag mismatch'):d.update(self.game,d.DEFAULT_REPO)
        self.assertFalse((self.game/'mods'/d.OWN).exists())
    def test_public_asset_no_auth_and_redirects(self):
        import io,urllib.request
        class Response(io.BytesIO):
            def geturl(self):return 'https://release-assets.githubusercontent.com/asset'
        opener=type('Opener',(),{'open':lambda self,req,timeout: Response(b'{}')})()
        with patch.object(d.urllib.request,'build_opener',return_value=opener) as mock:
            d.public_asset(d.DEFAULT_REPO,d.META,self.root/'manifest.json')
            handler=mock.call_args.args[0]
            req=urllib.request.Request('https://github.com/'+d.DEFAULT_REPO+'/releases/latest/download/'+d.META)
            self.assertIsNone(req.get_header('Authorization'))
            self.assertIsNotNone(handler.redirect_request(req,None,302,'',{},'https://github.com/'+d.DEFAULT_REPO+'/releases/download/v1.0.0/'+d.META));self.assertEqual(handler.tag,'v1.0.0')
            with self.assertRaises(ValueError):handler.redirect_request(req,None,302,'',{},'https://evil.example/asset')
            with self.assertRaises(ValueError):handler.redirect_request(req,None,302,'',{},'https://github.com/other/repo/releases/download/v1.0.0/'+d.META)
        self.assertEqual((self.root/'manifest.json').read_bytes(),b'{}')
    def test_public_publisher_visibility(self):
        with patch.object(d,'run',return_value=json.dumps({'nameWithOwner':d.DEFAULT_REPO,'isPrivate':False})):d.check_publish_repo(d.DEFAULT_REPO,'public')
        with patch.object(d,'run',return_value=json.dumps({'nameWithOwner':d.DEFAULT_REPO,'isPrivate':True})):
            with self.assertRaises(ValueError):d.check_publish_repo(d.DEFAULT_REPO,'public')
    def test_launch_only_after_success(self):
        exe=self.root/'Launcher.exe';exe.write_bytes(b'local launcher');d.write(d.dest(self.game,'.meridian-updater/start.json'),json.dumps({'repo':d.DEFAULT_REPO,'channel':'public','launcher':str(exe),'args':['--ordinary','profile name']}).encode())
        with patch.object(d,'update',side_effect=ValueError('bad release')),patch.object(d.subprocess,'Popen') as launch:
            with self.assertRaises(ValueError):d.start(self.game)
            launch.assert_not_called()
        with patch.object(d,'update') as upd,patch.object(d.subprocess,'Popen') as launch:d.start(self.game);upd.assert_called_once_with(self.game,d.DEFAULT_REPO,channel='public');launch.assert_called_once_with([str(exe),'--ordinary','profile name'],cwd=exe.parent,shell=False)
    def test_generic_setup_preserves_ordinary_launcher(self):
        exe=self.root/'Launcher.exe';exe.write_bytes(b'local');
        with patch.object(d,'update') as upd:d.setup(None,d.DEFAULT_REPO,game_dir=self.game,launcher=exe);upd.assert_called_once_with(self.game,d.DEFAULT_REPO,channel='public')
        c=json.loads(d.dest(self.game,'.meridian-updater/start.json').read_bytes());self.assertEqual(c['launcher'],str(exe));self.assertTrue((self.game/'Meridian Start.cmd').is_file());self.assertEqual(exe.read_bytes(),b'local')
    def test_frozen_windows_bootstrap_setup(self):
        exe=self.root/'MeridianStart.exe';exe.write_bytes(b'fake exe')
        with patch.object(d.sys,'frozen',True,create=True),patch.object(d.sys,'executable',str(exe)),patch.object(d,'update') as upd:
            path,_=d.setup(None,d.DEFAULT_REPO,game_dir=self.game)
        self.assertIn(b'MeridianStart.exe',path.read_bytes());self.assertNotIn(b'py -3',path.read_bytes());self.assertEqual(d.dest(self.game,'.meridian-updater/MeridianStart.exe').read_bytes(),b'fake exe')
    def test_no_overwrite_existing_start_command(self):
        (self.game/'Meridian Start.cmd').write_text('my local command')
        with patch.object(d,'update') as upd:
            with self.assertRaisesRegex(ValueError,'already exists'):d.setup(None,d.DEFAULT_REPO,game_dir=self.game)
            upd.assert_not_called();self.assertEqual((self.game/'Meridian Start.cmd').read_text(),'my local command')

    def test_release_guide_inventory_and_notice(self):
        source=self.root/'pack/localization/ae2-community-pages.json';source.parent.mkdir(parents=True)
        page='assets/ae2/ae2guide/_ru_ru/index.md';prefix='resourcepacks/Meridian-RU/'
        raw=json.dumps({'license':'AGPL-3.0-or-later','pages':[page]}).encode();source.write_bytes(raw)
        files={prefix+page:b'# editable',prefix+'THIRD_PARTY.md':b'notice',prefix+'LICENSE-AE2-GUIDE.txt':b'license'}
        d.include_guide_inventory(files,self.root)
        self.assertEqual(files[prefix+'AE2-COMMUNITY-PAGES.json'],raw)
        del files[prefix+page]
        with self.assertRaisesRegex(ValueError,'missing Markdown'):d.include_guide_inventory(files,self.root)
        files[prefix+page]=b'# editable';del files[prefix+'LICENSE-AE2-GUIDE.txt']
        with self.assertRaisesRegex(ValueError,'notice or license'):d.include_guide_inventory(files,self.root)

    def standard_profile(self,name='MultiMC',cfg='multimc.cfg'):
        root=self.root/'Launcher data';instance=root/'instances'/'Сборка кодекса';game=instance/'.minecraft'
        (game/'mods').mkdir(parents=True)
        (instance/'instance.cfg').write_text('name=Meridian')
        (instance/'mmc-pack.json').write_text(json.dumps({'components':[{'uid':'net.minecraft','version':'1.21.1'},{'uid':'net.neoforged','version':'21.1.268'}]}))
        (root/cfg).write_text('[General]\nInstanceDir=instances\n')
        exe=self.root/(name+'.exe');exe.write_bytes(b'local launcher')
        return root,instance,game,exe
    def test_utility_accepts_github_url_not_arbitrary_urls(self):
        self.assertEqual(d.repository_link(' https://github.com/Kwerd-u/meridian-modpack/ '),d.DEFAULT_REPO)
        for url in ('https://github.com.evil.example/a/b','https://user@github.com/a/b','http://github.com/a/b','https://github.com/a/b/tree/main','https://github.com/a/b?token=secret'):
            with self.assertRaises(ValueError):d.repository_link(url)
    def test_utility_auto_profile_for_both_supported_launchers(self):
        for name,cfg in (('MultiMC','multimc.cfg'),('PrismLauncher','prismlauncher.cfg')):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as t:
                old=self.root;self.root=Path(t)
                try:
                    root,instance,game,exe=self.standard_profile(name,cfg)
                    self.assertEqual(d.utility_profile(instance),(game,instance))
                    self.assertEqual(d.utility_profile(game),(game,instance))
                    self.assertEqual(d.utility_launch_plan(exe,instance),([str(exe),'--dir',str(root),'--launch','Сборка кодекса'],True))
                    (root/cfg).write_text('InstanceDir=other')
                    self.assertEqual(d.utility_launch_plan(exe,instance),([str(exe)],False))
                finally:self.root=old
    def test_utility_real_update_pipeline_then_launch_without_gh(self):
        root,instance,game,exe=self.standard_profile();m=self.manifest();calls=[]
        def download(repo,asset,path,tag=None):
            calls.append(asset)
            if asset==d.META:path.write_text(json.dumps(m));return m['tag']
            path.write_bytes(self.z.read_bytes());return tag
        settings=self.root/'settings.json';(game/'options.txt').write_text('key_key.jump:mine\n')
        with patch.object(d,'public_asset',side_effect=download),patch.object(d,'run',side_effect=AssertionError('gh must never run')),patch.object(d.subprocess,'Popen') as launch:
            result=d.utility_action('https://github.com/'+d.DEFAULT_REPO,game,exe,True,settings)
            self.assertEqual(result,('v1.0.0',4,True))
            launch.assert_called_once_with([str(exe),'--dir',str(root),'--launch',instance.name],cwd=exe.parent,shell=False)
            (game/'options.txt').write_text('key_key.jump:changed\n')
            self.assertEqual(d.utility_action(d.DEFAULT_REPO,game,exe,False,settings),('v1.0.0',0,True))
            self.assertEqual(launch.call_count,1)
        self.assertEqual(calls,[d.META,d.PAYLOAD,d.META]);self.assertEqual(d.utility_settings(settings)['folder'],str(game))
        self.assertEqual((game/'options.txt').read_text(),'key_key.jump:changed\n')
        self.assertFalse((game/'Meridian Start.cmd').exists())
    def test_utility_refuses_launch_after_error(self):
        _,_,game,exe=self.standard_profile()
        with patch.object(d,'update',side_effect=OSError('offline')),patch.object(d.subprocess,'Popen') as launch:
            with self.assertRaises(OSError):d.utility_action(d.DEFAULT_REPO,game,exe,True)
            launch.assert_not_called()
        self.assertFalse((game/'options.txt').exists())
    def test_utility_generic_launcher_open_only(self):
        exe=self.root/'Other.exe';exe.write_bytes(b'local')
        with patch.object(d,'update',return_value=('v1.0.0',0)),patch.object(d.subprocess,'Popen') as launch:
            self.assertEqual(d.utility_action(d.DEFAULT_REPO,self.game,exe,True),('v1.0.0',0,False))
            launch.assert_called_once_with([str(exe)],cwd=exe.parent,shell=False)
    def test_utility_wrong_loader_rejected_before_update(self):
        _,instance,game,exe=self.standard_profile()
        (instance/'mmc-pack.json').write_text('{"components":[]}')
        with patch.object(d,'update') as update:
            with self.assertRaisesRegex(ValueError,'Install Minecraft'):d.utility_action(d.DEFAULT_REPO,game,exe,True)
            update.assert_not_called()

    def test_windows_native_tls_remains_verified(self):
        import ssl,sys,types
        native=ssl.create_default_context()
        with patch.object(d.sys,'platform','win32'),patch.dict(sys.modules,{'truststore':types.SimpleNamespace(SSLContext=lambda protocol:native)}):
            self.assertIs(d.https_context(),native)
            self.assertTrue(native.check_hostname);self.assertEqual(native.verify_mode,ssl.CERT_REQUIRED)
    def test_frozen_windows_missing_tls_dependency_fails_closed(self):
        import sys
        with patch.object(d.sys,'platform','win32'),patch.object(d.sys,'frozen',True,create=True),patch.dict(sys.modules,{'truststore':None}):
            with self.assertRaisesRegex(RuntimeError,'Windows TLS dependency'):d.https_context()
    def test_saved_old_default_migrates_only_exact_url(self):
        path=self.root/'settings.json';data={'repo':'https://github.com/Kwerd-u/meridian-distribution','folder':str(self.game),'launcher':'local.exe'}
        path.write_text(json.dumps(data));result=d.utility_settings(path)
        self.assertEqual(result['repo'],'https://github.com/'+d.DEFAULT_REPO)
        self.assertEqual(result['folder'],data['folder'])
        data['repo']='https://github.com/Someone/meridian-distribution';path.write_text(json.dumps(data))
        self.assertEqual(d.utility_settings(path),data)
    def test_certificate_error_never_retries_insecurely(self):
        import ssl,urllib.error
        err=urllib.error.URLError(ssl.SSLCertVerificationError('certificate failed'))
        opener=type('Opener',(),{'open':lambda self,req,timeout:(_ for _ in ()).throw(err)})()
        with patch.object(d.urllib.request,'build_opener',return_value=opener) as factory:
            with self.assertRaises(urllib.error.URLError):d.public_asset(d.DEFAULT_REPO,d.META,self.root/'manifest')
            factory.assert_called_once()
            handler=factory.call_args.args[1]
            self.assertTrue(handler._context.check_hostname);self.assertEqual(handler._context.verify_mode,ssl.CERT_REQUIRED)
        self.assertIn('TLS не отключена',d.tls_problem(err))
    def test_network_check_validates_without_mutating_game(self):
        m=self.manifest()
        def fetch(repo,asset,path,tag=None):path.write_text(json.dumps(m));return m['tag']
        with patch.object(d,'public_asset',side_effect=fetch),patch.object(d,'update') as update:
            d.network_check(d.DEFAULT_REPO);update.assert_not_called()

    def test_exact_alternative_requires_filename_hash_and_source(self):
        name=next(iter(d.ALTERNATIVES));digest,url=d.ALTERNATIVES[name]
        row={'sha512':digest,'source':'https://www.curseforge.com/minecraft/mc-mods/framework/files/7530361'}
        self.assertEqual(d.alternative(name,row),url)
        self.assertIsNone(d.alternative(name,{**row,'sha512':'0'*128}))
        self.assertIsNone(d.alternative('renamed.jar',row))
    def test_alternative_is_staged_not_manual(self):
        name='framework-neoforge-1.21.1-0.13.11.jar';digest,_=d.ALTERNATIVES[name];m=self.manifest()
        m['mods'][name]={'sha512':digest,'source':'https://www.curseforge.com/minecraft/mc-mods/framework/files/7530361'}
        with patch.object(d,'fetch_mod',side_effect=ValueError('network fail')) as fetch:
            with self.assertRaisesRegex(ValueError,'network fail'):d.update_files(self.game,m,self.stage,self.z)
            fetch.assert_called_once();self.assertFalse((self.game/'mods'/d.OWN).exists())
    def test_ftb_import_has_only_four_references(self):
        path=self.root/'ftb.zip';d.ftb_import_zip(path)
        with zipfile.ZipFile(path) as z:
            self.assertEqual(set(z.namelist()),{'manifest.json','overrides/'})
            m=json.loads(z.read('manifest.json'))
            self.assertEqual({(x['projectID'],x['fileID']) for x in m['files']},set(d.FTB_FILES.values()))
            self.assertEqual(m['minecraft']['modLoaders'][0]['id'],'neoforge-21.1.268')
    def extra_fixture(self):
        m=self.manifest();name='extra.jar';b=b'extra';notice=b'license'
        m['mods'][name]={'sha512':H(b),'source':'https://www.curseforge.com/minecraft/mc-mods/foo/files/1'}
        files={'mods/'+name:b,'.meridian-updater/extra-licenses/'+name+'/LICENSE.txt':notice}
        extra=self.root/'extra.zip'
        with zipfile.ZipFile(extra,'w') as z:
            for n,data in files.items():z.writestr(n,data)
        m['extra']={'sha512':d.sha(extra),'files':{n:H(b) for n,b in files.items()}}
        return m,extra
    def test_optional_extra_archive_stages_hashes_and_license(self):
        m,extra=self.extra_fixture()
        with patch.object(d,'fetch_mod',side_effect=AssertionError('not network mod')):
            self.assertEqual(d.update_files(self.game,m,self.stage,self.z,extra_payload=extra),6)
        self.assertEqual((self.game/'mods/extra.jar').read_bytes(),b'extra')
        self.assertEqual((self.game/'.meridian-updater/extra-licenses/extra.jar/LICENSE.txt').read_bytes(),b'license')
    def test_extra_bad_checksum_and_unpinned_path_refused(self):
        m,extra=self.extra_fixture();extra.write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError,'checksum'):d.update_files(self.game,m,self.stage,self.z,extra_payload=extra)
        self.assertFalse((self.game/'mods'/d.OWN).exists())
        m['extra']['files']['saves/world']=H(b'secret')
        with self.assertRaises(ValueError):d.validate(m)
    def test_extra_policy_requires_review_and_excludes_ftb(self):
        root=self.root/'source';(root/'pack').mkdir(parents=True)
        n='ftb-chunks-neoforge-2101.1.25.jar';b=b'ftb'
        data={'schema':1,'mods':{n:{'sha512':H(b),'license':'All Rights Reserved','permission':'https://example.com','notices':['LICENSE.txt']}}}
        (root/'pack/extra-mods.json').write_text(json.dumps(data))
        with patch.object(d,'run',return_value=''):
            with self.assertRaisesRegex(ValueError,'FTB binaries excluded'):d.create_extra(self.game,self.root,{n:{'sha512':H(b)}},root)
