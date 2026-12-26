import zipfile,subprocess,os,sys,json
from pathlib import Path
p=Path('pack')
cp=';'.join(str(f) for f in [*p.glob('runtime/net/neoforged/neoforge/*/*client.jar'),*(p/'runtime').rglob('*.jar'),*Path('mods').glob('ftb*.jar'),*Path('mods').glob('appliedenergistics*.jar')] if 'installer.jar' not in f.name)
for cl,mod in [('Meridian','meridian'),('Probe','meridianprobe')]:
 if cl not in sys.argv:continue
 out=p/cl
 subprocess.run([r'C:\Program Files\Java\jdk-25\bin\javac.exe','-proc:none','--release','21','-cp',cp,'-d',str(out),str((p/'lab' if cl=='Probe' else p)/(cl+'.java'))],check=True)
 deps='create mekanism powah ae2 ars_nouveau immersiveengineering industrialforegoing occultism primalmagick irons_spellbooks aether cataclysm'.split() if cl=='Meridian' else ['ftbquests']
 meta=f'modLoader="javafml"\nloaderVersion="[4,)"\nlicense="All Rights Reserved"\n[[mods]]\nmodId="{mod}"\nversion="1.0.0"\ndisplayName="{cl}"\n'
 for d in deps:meta+=f'[[dependencies.{mod}]]\nmodId="{d}"\ntype="required"\nversionRange="[0,)"\nordering="AFTER"\nside="BOTH"\n'
 with zipfile.ZipFile(('pack/lab/mods/' if cl=='Probe' else 'mods/')+mod+'-1.0.0.jar','w',zipfile.ZIP_DEFLATED) as z:
  z.writestr('META-INF/neoforge.mods.toml',meta)
  for f in out.rglob('*'):
   if f.is_file():z.write(f,f.relative_to(out))


