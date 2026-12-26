package probe;

import com.google.gson.*;
import dev.ftb.mods.ftbquests.quest.ServerQuestFile;
import dev.ftb.mods.ftbquests.quest.task.ItemTask;
import dev.ftb.mods.ftbquests.quest.reward.ItemReward;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.commands.Commands;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.locale.Language;
import net.minecraft.network.chat.*;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.Difficulty;
import net.minecraft.world.item.*;
import net.minecraft.world.item.crafting.*;
import net.minecraft.world.level.*;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.presets.WorldPresets;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.event.RegisterCommandsEvent;
import net.neoforged.neoforge.event.server.ServerStartedEvent;
import net.neoforged.neoforge.event.tick.PlayerTickEvent;
import java.nio.file.*;
import java.util.*;
import java.util.stream.Collectors;
import java.nio.charset.StandardCharsets;

@Mod("meridianprobe")
public final class Probe {
    private static final Path MARKER=Path.of(".meridian-qa","active.json");
    private Path runDir;
    private String run;
    private JsonObject expected;
    private boolean started, languageChecked, autoOnly;
    private volatile boolean serverReady, done, autoDone;
    private int ticks, wait, negativeTicks, manual;
    private ItemTask lockedProbe;
    private boolean structureChecked, negativeChecked, aeroKitGiven;
    private String current="";
    private final Set<String> passed=new HashSet<>(), invalid=new HashSet<>();
    private static final String[] MANUAL={
        "Откройте книгу квестов (O/Щ), главы I, IX, XII и практикум Aeronautics: основной маршрут должен быть ясной змейкой без пересечений, практикумы — отдельными рядами. Проверьте подписи этапов и переходы.",
        "В JEI откройте механизм точности Create: единственный рецепт — сборка от катушки Меридиана, пять циклов, два результата. Проверьте новые рецепты физического сборщика и линзы (требуют процессор и гироскоп соответственно); карта должна вести к их материалам.",
        "Откройте руководства и несколько подсказок русских модов; проверьте читаемость и форматирование. Откройте инвентарь: фиолетовых стрелок нет, автопополнение не отключено.",
        "Aeronautics: в этом одноразовом мире выдаётся набор для проверки. Медовым клеем соедините несколько досок, установите сборщик согласно Ponder, активируйте рычагом. Убедитесь, что платформа движется как единое физическое тело, затем разберите её. На безопасной небольшой платформе проверьте двигатель с топливом и винт. Засчитывайте только реально проверенное; при сбое нажмите ОШИБКА."
    };
    public Probe(){
        if(!Files.isRegularFile(MARKER))return;
        try{
            var marker=JsonParser.parseString(Files.readString(MARKER)).getAsJsonObject();
            run=marker.get("run").getAsString();
            if(!run.matches("MeridianQA-[a-f0-9]{32}"))throw new IllegalArgumentException("run id");
            runDir=Path.of(".meridian-qa",run);
            if(Files.exists(Path.of("saves",run)) || Files.exists(runDir.resolve("events.tsv")))throw new IllegalStateException("run already exists");
            expected=JsonParser.parseString(Files.readString(runDir.resolve("expected.json"))).getAsJsonObject();
            autoOnly=marker.has("auto_only")&&marker.get("auto_only").getAsBoolean();
            NeoForge.EVENT_BUS.addListener(this::tick);
            NeoForge.EVENT_BUS.addListener(this::player);
            NeoForge.EVENT_BUS.addListener(this::server);
            NeoForge.EVENT_BUS.addListener(this::commands);
        }catch(Exception e){throw new IllegalStateException("Meridian QA cannot arm",e);}
    }
    private synchronized void record(String kind,String... fields){
        try{
            var line=new StringJoiner("\t").add(run).add(kind);
            for(String s:fields)line.add(s.replace('\n',' ').replace('\r',' ').replace('\t',' '));
            Files.writeString(runDir.resolve("events.tsv"),line+"\n",StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,StandardOpenOption.APPEND);
        }catch(Exception e){done=true;throw new IllegalStateException("QA report write failed",e);}
    }
    private void fail(String detail){record("FAIL",detail);record("ABORT");done=true;}
    private boolean safe(ServerPlayer p){return started && p.server.isSingleplayer() &&
            p.server.getWorldData().getLevelName().equals(run);}
    private static void require(boolean value,String detail){if(!value)throw new IllegalStateException(detail);}
    private static String id(ItemStack st){return BuiltInRegistries.ITEM.getKey(st.getItem()).toString();}
    private static ItemStack stack(String name){
        var key=ResourceLocation.parse(name);
        require(BuiltInRegistries.ITEM.containsKey(key),"unregistered item "+name);
        var st=BuiltInRegistries.ITEM.get(key).getDefaultInstance();
        require(!st.isEmpty(),"empty item "+name);
        return st;
    }
    private static String sha256(byte[] b)throws Exception{
        return java.util.HexFormat.of().formatHex(java.security.MessageDigest.getInstance("SHA-256").digest(b));
    }
    private void checkLocalization(Minecraft m)throws Exception{
        var diagnostic=new JsonObject();diagnostic.addProperty("run",run);
        String locale=m.getLanguageManager().getSelected();diagnostic.addProperty("locale",locale);
        var selected=new JsonArray();m.getResourcePackRepository().getSelectedIds().forEach(selected::add);
        diagnostic.add("selected_packs",selected);
        var lang=Language.getInstance();
        var strings=expected.getAsJsonObject("language");var diffs=new JsonArray();
        for(var entry:strings.entrySet()){
            String key=entry.getKey(),want=entry.getValue().getAsString();
            want=want.replaceAll("%(\\d+\\$)?[\\d.]*[df]","%$1s");
            String actual=lang.has(key)?lang.getOrDefault(key):null;
            if(!Objects.equals(actual,want)){
                var issue=new JsonObject();issue.addProperty("key",key);
                issue.addProperty("expected",want);issue.addProperty("actual",actual);
                diffs.add(issue);
            }
        }
        var resources=expected.getAsJsonObject("language_assets");var badAssets=new JsonArray();
        for(var entry:resources.entrySet()){
            String name=entry.getKey(),want=entry.getValue().getAsString();
            var stack=m.getResourceManager().getResourceStack(ResourceLocation.parse(name));
            var sources=new JsonArray();boolean topMatches=false;
            for(int i=0;i<stack.size();i++){
                var resource=stack.get(i);var source=new JsonObject();
                source.addProperty("pack",resource.sourcePackId());
                try(var in=resource.open()){
                    String actual=sha256(in.readAllBytes());source.addProperty("sha256",actual);
                    if(i==stack.size()-1)topMatches=actual.equals(want);
                }catch(Exception ex){source.addProperty("error",ex.toString());}
                sources.add(source);
            }
            if(!topMatches){
                var issue=new JsonObject();issue.addProperty("resource",name);issue.addProperty("expected_sha256",want);
                issue.add("stack_low_to_high",sources);badAssets.add(issue);
            }
        }
        boolean ok=locale.equals("ru_ru")&&diffs.isEmpty()&&badAssets.isEmpty();
        diagnostic.addProperty("status",ok?"PASS":"FAIL");
        diagnostic.addProperty("strings_checked",strings.size());diagnostic.addProperty("assets_checked",resources.size());
        diagnostic.add("string_differences",diffs);diagnostic.add("asset_differences",badAssets);
        byte[] bytes=new GsonBuilder().setPrettyPrinting().disableHtmlEscaping().serializeNulls().create().toJson(diagnostic).getBytes(StandardCharsets.UTF_8);
        Files.write(runDir.resolve("localization-differences.json"),bytes,StandardOpenOption.CREATE_NEW);
        record("LOCALIZATION",Integer.toString(strings.size()),Integer.toString(diffs.size()),
                Integer.toString(resources.size()),Integer.toString(badAssets.size()),ok?"PASS":"FAIL",sha256(bytes));
        if(!ok)record("FAIL","localization: locale="+locale+", string differences="+diffs.size()+", resource differences="+badAssets.size());
    }

    void tick(ClientTickEvent.Post e){
        var m=Minecraft.getInstance();
        if(!started && m.screen instanceof TitleScreen && m.getOverlay()==null){
            started=true;record("START");
            try{
                // Localization and quest/recipe acceptance are independent checks.
                // A failed language check must never prevent collection of game evidence.
                try { checkLocalization(m); }
                catch(Throwable t){record("FAIL","localization diagnostic: "+t);}
                languageChecked=true;
                m.createWorldOpenFlows().createFreshLevel(run,
                    new LevelSettings(run,GameType.SURVIVAL,false,Difficulty.NORMAL,false,new GameRules(),WorldDataConfiguration.DEFAULT),
                    new WorldOptions(47111L,true,false),WorldPresets::createNormalWorldDimensions,m.screen);
            }catch(Throwable t){fail("client setup: "+t);}
        }
        // Never close arbitrary screens or touch arbitrary worlds after arming.
        if(started && !autoDone && m.player!=null && m.isPaused() && m.screen!=null
                && m.getSingleplayerServer()!=null && m.getSingleplayerServer().getWorldData().getLevelName().equals(run))m.setScreen(null);
        if(done){
            if(m.level!=null && m.getSingleplayerServer()!=null && m.getSingleplayerServer().getWorldData().getLevelName().equals(run)){
                m.level.disconnect();m.disconnect();
            }
            m.stop();
        }
    }
    private static String recipeDifference(com.google.gson.JsonElement want,com.google.gson.JsonElement got,String path){
        if(Objects.equals(want,got))return null;
        if(want!=null&&got!=null&&want.isJsonObject()&&got.isJsonObject()){
            var keys=new TreeSet<String>();
            keys.addAll(want.getAsJsonObject().keySet());keys.addAll(got.getAsJsonObject().keySet());
            for(String key:keys){
                String diff=recipeDifference(want.getAsJsonObject().get(key),got.getAsJsonObject().get(key),path+"."+key);
                if(diff!=null)return diff;
            }
        }
        if(want!=null&&got!=null&&want.isJsonArray()&&got.isJsonArray()
                &&want.getAsJsonArray().size()==got.getAsJsonArray().size()){
            for(int i=0;i<want.getAsJsonArray().size();i++){
                String diff=recipeDifference(want.getAsJsonArray().get(i),got.getAsJsonArray().get(i),path+"["+i+"]");
                if(diff!=null)return diff;
            }
        }
        return path+" expected="+want+" actual="+got;
    }
    void server(ServerStartedEvent event){
        var s=event.getServer();
        if(!started || !s.isSingleplayer() || !s.getWorldData().getLevelName().equals(run))return;
        try{
            var rm=s.getRecipeManager();var access=s.registryAccess();var level=s.overworld();
            var recipes=expected.getAsJsonObject("recipe_inputs");
            for(var entry:recipes.entrySet()){
                String name=entry.getKey();
                try{
                    var spec=entry.getValue().getAsJsonObject();
                    var key=ResourceLocation.parse(name);
                    var holder=rm.byKey(key).orElseThrow();
                    var r=holder.value();
                    ItemStack result;
                    String type=spec.get("type").getAsString();
                    if(spec.has("verification")&&spec.get("verification").getAsString().equals("upstream_codec")){
                        var ops=access.createSerializationContext(com.mojang.serialization.JsonOps.INSTANCE);
                        var encoded=Recipe.CODEC.encodeStart(ops,r).getOrThrow().getAsJsonObject();
                        // Normalize the pinned upstream recipe using exactly the live registry codec.
                        // Create may normalize weights and transitional inputs when decoding; raw JSON
                        // and re-encoded JSON are not required to have identical shapes.
                        var comparable=spec.deepCopy();comparable.remove("verification");
                        var decoded=Recipe.CODEC.parse(ops,comparable).getOrThrow();
                        var canonical=Recipe.CODEC.encodeStart(ops,decoded).getOrThrow();
                        String diff=recipeDifference(canonical,encoded,"recipe");
                        require(diff==null,"upstream machine recipe differs: "+diff);
                        var out=encoded.has("result")?encoded.getAsJsonObject("result"):encoded.getAsJsonArray("results").get(0).getAsJsonObject();
                        result=stack(out.get("id").getAsString());result.setCount(out.has("count")?out.get("count").getAsInt():1);
                    }else if(r instanceof CraftingRecipe cr){
                        var cells=new ArrayList<ItemStack>();
                        for(var v:spec.getAsJsonArray("ingredients"))
                            cells.add(stack(v.getAsJsonObject().get("item").getAsString()));
                        while(cells.size()<9)cells.add(ItemStack.EMPTY);
                        var grid=CraftingInput.of(3,3,cells);
                        var hit=rm.getRecipeFor(RecipeType.CRAFTING,grid,level).orElseThrow();
                        require(hit.id().equals(key),"crafting chose "+hit.id()+" instead of "+key);
                        result=hit.value().assemble(grid,access);
                    }else if(type.equals("ae2:inscriber")){
                        var i=spec.getAsJsonObject("ingredients");
                        var hit=appeng.blockentity.misc.InscriberRecipes.findRecipe(level,
                            stack(i.getAsJsonObject("middle").get("item").getAsString()),
                            stack(i.getAsJsonObject("top").get("item").getAsString()),
                            stack(i.getAsJsonObject("bottom").get("item").getAsString()),true);
                        require(hit!=null,"inscriber did not match");
                        result=hit.getResultItem();
                    }else if(type.equals("powah:energizing")){
                        var cells=new ArrayList<ItemStack>();cells.add(ItemStack.EMPTY);
                        for(var v:spec.getAsJsonArray("ingredients"))cells.add(stack(v.getAsJsonObject().get("item").getAsString()));
                        while(cells.size()<7)cells.add(ItemStack.EMPTY);
                        RecipeInput input=new RecipeInput(){
                            public int size(){return cells.size();}
                            public ItemStack getItem(int i){return cells.get(i);}
                        };
                        require(((Recipe)r).matches(input,level),"orb ingredients did not match");
                        require(r instanceof owmii.powah.block.energizing.EnergizingRecipe p
                                && p.getEnergy()==spec.get("energy").getAsLong(),"orb energy mismatch");
                        result=((Recipe)r).assemble(input,access);
                    }else if(type.equals("create:sequenced_assembly")){
                        // The live Create codec proves registration, input, 5 loops, deployer
                        // stages and exact deterministic output; it does not simulate a real belt.
                        var encoded=Recipe.CODEC.encodeStart(access.createSerializationContext(com.mojang.serialization.JsonOps.INSTANCE),r)
                                .getOrThrow().getAsJsonObject();
                        for(String field:List.of("type","ingredient","transitional_item","sequence","loops"))
                            require(Objects.equals(encoded.get(field),spec.get(field)),"sequence field differs "+field);
                        var results=encoded.getAsJsonArray("results");require(results.size()==1,"sequence must have one deterministic result");
                        var out=results.get(0).getAsJsonObject();
                        result=stack(out.get("id").getAsString());result.setCount(out.has("count")?out.get("count").getAsInt():1);
                    }else if(type.equals("create:pressing")||type.equals("mekanism:enriching")){
                        var i=type.equals("create:pressing")?spec.getAsJsonArray("ingredients").get(0).getAsJsonObject():spec.getAsJsonObject("input");
                        var st=stack(i.get("item").getAsString());
                        if(i.has("count"))st.setCount(i.get("count").getAsInt());
                        var input=new SingleRecipeInput(st);
                        require(((Recipe)r).matches(input,level),"machine input mismatch");
                        result=r.getResultItem(access);
                    }else throw new IllegalStateException("unsupported recipe type "+type);
                    var want=expected.getAsJsonObject("recipes").getAsJsonArray(name);
                    require(id(result).equals(want.get(0).getAsString())&&result.getCount()==want.get(1).getAsInt(),"wrong result");
                    record("RECIPE",name,id(result),Integer.toString(result.getCount()));
                }catch(Throwable t){record("FAIL","recipe "+name+": "+t);}
            }
            for(var entry:expected.getAsJsonObject("grid").entrySet()){
                String name=entry.getKey();
                try{
                    var spec=entry.getValue().getAsJsonObject();
                    var cells=new ArrayList<ItemStack>();
                    for(var v:spec.getAsJsonArray("slots")){
                        String item=v.getAsString();cells.add(item.equals("minecraft:air")?ItemStack.EMPTY:stack(item));
                    }
                    var input=CraftingInput.of(3,3,cells);
                    var hit=rm.getRecipeFor(RecipeType.CRAFTING,input,level).orElseThrow();
                    var result=hit.value().assemble(input,access);
                    if(expected.getAsJsonObject("expert_gates").has(name))
                        require(hit.id().toString().equals(name),"expert gate selected "+hit.id()+" instead of "+name);
                    require(id(result).equals(spec.get("item").getAsString())&&result.getCount()==spec.get("count").getAsInt(),"grid result: selected "+hit.id()+" -> "+id(result)+" x"+result.getCount()+", expected "+spec.get("item").getAsString()+" x"+spec.get("count").getAsInt());
                    record("GRID",name,id(result),Integer.toString(result.getCount()));
                }catch(Throwable t){record("FAIL","grid "+name+": "+t);}
            }
            for(var entry:expected.getAsJsonObject("processes").entrySet()){
                String name=entry.getKey();
                try{
                    var spec=entry.getValue().getAsJsonObject();
                    var r=rm.byKey(ResourceLocation.parse(name)).orElseThrow().value();
                    var st=stack(spec.get("input").getAsString());st.setCount(spec.get("input_count").getAsInt());
                    var input=new SingleRecipeInput(st);
                    // Some recipes use an amount wrapper; verify the exact selected input rather than a guessed output.
                    require(((Recipe)r).matches(input,level),"process does not match");
                    var hit=(RecipeHolder)rm.getRecipeFor((RecipeType)r.getType(),input,level).orElseThrow();
                    var result=((Recipe)hit.value()).getResultItem(access);
                    require(id(result).equals(spec.get("item").getAsString())&&result.getCount()==spec.get("count").getAsInt(),"process output mismatch: selected "+hit.id()+" -> "+id(result)+" x"+result.getCount()+", expected "+spec.get("item").getAsString()+" x"+spec.get("count").getAsInt());
                    record("PROCESS",name,id(result),Integer.toString(result.getCount()));
                }catch(Throwable t){record("FAIL","process "+name+": "+t);}
            }
            for(var entry:expected.getAsJsonObject("expert_gates").entrySet()){
                String name=entry.getKey();
                try{
                    var spec=entry.getValue().getAsJsonObject();String kind=spec.get("kind").getAsString();
                    String target=spec.get("item").getAsString();
                    if(kind.equals("old_grid")){
                        var cells=new ArrayList<ItemStack>();
                        for(var v:spec.getAsJsonArray("slots")){
                            String item=v.getAsString();cells.add(item.equals("minecraft:air")?ItemStack.EMPTY:stack(item));
                        }
                        var input=CraftingInput.of(3,3,cells);
                        var hit=rm.getRecipeFor(RecipeType.CRAFTING,input,level);
                        require(hit.isEmpty()||!id(hit.get().value().assemble(input,access)).equals(target),
                                "old recipe still crafts "+target);
                    }else if(kind.equals("old_orb")){
                        var cells=new ArrayList<ItemStack>();cells.add(ItemStack.EMPTY);
                        for(var v:spec.getAsJsonArray("inputs"))cells.add(stack(v.getAsString()));
                        while(cells.size()<7)cells.add(ItemStack.EMPTY);
                        RecipeInput input=new RecipeInput(){
                            public int size(){return cells.size();}
                            public ItemStack getItem(int i){return cells.get(i);}
                        };
                        var holder=rm.byKey(ResourceLocation.parse(name)).orElseThrow();
                        require(!((Recipe)holder.value()).matches(input,level),"old orb recipe still matches");
                    }else throw new IllegalStateException("unknown gate control "+kind);
                    record("GATE",name);
                }catch(Throwable t){record("FAIL","expert gate "+name+": "+t);}
            }
            for(var v:expected.getAsJsonArray("removed_recipes")){
                String name=v.getAsString();
                if(rm.byKey(ResourceLocation.parse(name)).isPresent())record("FAIL","removed recipe remains "+name);
                else record("REMOVED",name);
            }
            if(expected.has("scope")&&expected.get("scope").getAsString().equals("RECIPES")){
                // A separately labelled, recipe-only follow-up: never produce fake quest/manual evidence.
                record("RECIPE_RECHECK");record("AUTO_FINISH","0");record("FINISH","0");
                autoDone=true;done=true;
            }else serverReady=true;
        }catch(Throwable t){fail("server initialization: "+t);}
    }
    private boolean dependenciesPassed(JsonObject spec){
        for(var d:spec.getAsJsonArray("deps"))if(!passed.contains(d.getAsString()))return false;
        return true;
    }
    private void invalidQuest(String qi,String detail){
        if(invalid.add(qi))record("FAIL","quest "+qi+": "+detail);
    }
    private void resetQuestInventory(ServerPlayer p){
        p.getInventory().clearContent();p.inventoryMenu.broadcastChanges();current="";wait=0;
    }
    private void finishAutomatic(ServerPlayer p,JsonObject expectedQuests){
        for(var entry:expectedQuests.entrySet()){
            String qi=entry.getKey();
            if(!passed.contains(qi)&&!invalid.contains(qi)){
                var blockers=new ArrayList<String>();
                for(var d:entry.getValue().getAsJsonObject().getAsJsonArray("deps"))
                    if(!passed.contains(d.getAsString()))blockers.add(d.getAsString());
                record("BLOCKED",qi,String.join(",",blockers));
            }
        }
        if(passed.size()!=expectedQuests.size())record("FAIL","quest QA incomplete: "+passed.size()+"/"+expectedQuests.size());
        resetQuestInventory(p);
        record("AUTO_FINISH",Integer.toString(passed.size()));autoDone=true;
        if(autoOnly){record("FINISH",Integer.toString(passed.size()));done=true;}
        else showManual(p);
    }
    void player(PlayerTickEvent.Post e){
        if(!(e.getEntity() instanceof ServerPlayer p)||!safe(p)||done||autoDone||!serverReady||!languageChecked)return;
        try{
            p.setInvulnerable(true);
            if(++ticks<25)return;
            var file=ServerQuestFile.INSTANCE;require(file!=null,"quest file missing");
            var team=file.getOrCreateTeamData(p);
            var expectedQuests=expected.getAsJsonObject("quests");
            var list=file.getAllTasks().stream().filter(t->t instanceof ItemTask).map(t->(ItemTask)t)
                    .sorted(Comparator.comparingLong(t->t.getId())).toList();
            if(!structureChecked){
                if(list.size()!=expectedQuests.size())record("FAIL","quest count "+list.size()+" expected "+expectedQuests.size());
                var discovered=new HashSet<String>();
                for(var task:list){
                    var q=task.getQuest();String qi=q.getCodeString();
                    try{
                        require(discovered.add(qi)&&expectedQuests.has(qi),"unexpected or duplicated quest "+qi);
                        var spec=expectedQuests.getAsJsonObject(qi);
                        require(q.getTasks().size()==1&&q.getRewards().size()==1,"quest structure "+qi);
                        var reward=(ItemReward)q.getRewards().iterator().next();
                        require(task.getCodeString().equals(spec.get("task").getAsString()),"task id "+qi);
                        require(id(task.getItemStack()).equals(spec.get("item").getAsString())&&task.getMaxProgress()==1,
                            "task expected "+spec.get("item").getAsString()+" but loaded "+id(task.getItemStack())+" count="+task.getMaxProgress());
                        require(!task.getItemStack().isEmpty()&&task.test(task.getItemStack()),"task rejects target "+qi);
                        require(!task.test(ItemStack.EMPTY),"task matches empty "+qi);
                        require(!task.consumesResources(),"task consumes resources "+qi);
                        require(reward.getCodeString().equals(spec.get("reward").getAsString())
                                &&id(reward.getItem()).equals(spec.get("reward_item").getAsString())
                                &&reward.getCount()==spec.get("reward_count").getAsInt(),"reward "+qi);
                        var deps=q.streamDependencies().map(x->x.getCodeString()).collect(Collectors.toSet());
                        var want=new HashSet<String>();spec.getAsJsonArray("deps").forEach(x->want.add(x.getAsString()));
                        require(deps.equals(want),"dependencies "+qi);
                        require(!team.isCompleted(q)&&!team.isRewardClaimed(p.getUUID(),reward),"unexpected pre-completion "+qi);
                        if(!deps.isEmpty()&&lockedProbe==null&&!id(task.getItemStack()).equals("minecraft:crafting_table")
                                &&!q.areDependenciesComplete(team))lockedProbe=task;
                    }catch(Throwable bad){invalidQuest(qi,bad.toString());}
                }
                for(var entry:expectedQuests.entrySet())if(!discovered.contains(entry.getKey()))
                    invalidQuest(entry.getKey(),"missing or non-item task; expected "+entry.getValue().getAsJsonObject().get("item").getAsString());
                record("STRUCTURE",Integer.toString(discovered.size()),Integer.toString(invalid.size()));
                resetQuestInventory(p);structureChecked=true;
                if(lockedProbe==null||invalid.contains(lockedProbe.getQuest().getCodeString())){
                    record("FAIL","no valid locked task for negative control");record("NEGATIVE","NOT_RUN");negativeChecked=true;
                }else{p.addItem(lockedProbe.getItemStack().copy());p.inventoryMenu.broadcastChanges();}
                return;
            }
            if(!negativeChecked){
                if(team.isCompleted(lockedProbe.getQuest())){
                    invalidQuest(lockedProbe.getQuest().getCodeString(),"locked quest completed ahead of dependency");
                    record("NEGATIVE","FAIL");resetQuestInventory(p);negativeChecked=true;return;
                }
                if(++negativeTicks<80)return;
                resetQuestInventory(p);record("NEGATIVE",lockedProbe.getQuest().getCodeString());
                negativeChecked=true;return;
            }
            // Only count a quest once its own structure and every dependency were actually verified.
            for(var task:list){
                var q=task.getQuest();String qi=q.getCodeString();
                if(passed.contains(qi)||invalid.contains(qi)||!expectedQuests.has(qi))continue;
                if(!team.isCompleted(q)||!dependenciesPassed(expectedQuests.getAsJsonObject(qi)))continue;
                try{
                    var reward=(ItemReward)q.getRewards().iterator().next();
                    require(q.areDependenciesComplete(team),"quest completed without dependencies "+qi);
                    require(!team.isRewardClaimed(p.getUUID(),reward),"already claimed "+qi);
                    int before=p.getInventory().countItem(reward.getItem().getItem());
                    team.claimReward(p,reward,false);
                    int delta=p.getInventory().countItem(reward.getItem().getItem())-before;
                    require(team.isRewardClaimed(p.getUUID(),reward)&&delta==reward.getCount(),"reward count "+qi+" actual="+delta);
                    int after=p.getInventory().countItem(reward.getItem().getItem());
                    team.claimReward(p,reward,false);
                    require(p.getInventory().countItem(reward.getItem().getItem())==after,"duplicate reward "+qi);
                    passed.add(qi);record("QUEST",qi,id(task.getItemStack()),id(reward.getItem()),Integer.toString(delta));
                    current="";wait=0;
                }catch(Throwable bad){invalidQuest(qi,bad.toString());resetQuestInventory(p);}
                return;
            }
            if(passed.size()==expectedQuests.size()){finishAutomatic(p,expectedQuests);return;}
            for(var task:list){
                var q=task.getQuest();String qi=q.getCodeString();
                if(passed.contains(qi)||invalid.contains(qi)||!expectedQuests.has(qi)
                    ||!dependenciesPassed(expectedQuests.getAsJsonObject(qi)))continue;
                try{
                    require(q.areDependenciesComplete(team),"verified predecessors not recognized by FTB");
                    if(!current.equals(qi)){
                        resetQuestInventory(p);current=qi;
                        require(p.addItem(task.getItemStack().copy()),"could not give task item "+qi);
                        p.inventoryMenu.broadcastChanges();
                    }
                    require(++wait<=200,"quest timeout "+id(task.getItemStack()));
                }catch(Throwable bad){invalidQuest(qi,bad.toString());resetQuestInventory(p);}
                return;
            }
            finishAutomatic(p,expectedQuests);
        }catch(Throwable t){fail("quest execution: "+t);}
    }
    void commands(RegisterCommandsEvent event){
        event.getDispatcher().register(Commands.literal("meridianqa")
            .then(Commands.literal("repeat").executes(c->{var p=c.getSource().getPlayerOrException();if(safe(p)&&autoDone&&!done)showManual(p);return 1;}))
            .then(Commands.literal("answer").then(Commands.argument("step",com.mojang.brigadier.arguments.IntegerArgumentType.integer(1,MANUAL.length))
                .then(Commands.literal("pass").executes(c->answer(c.getSource().getPlayerOrException(),com.mojang.brigadier.arguments.IntegerArgumentType.getInteger(c,"step"),"PASS")))
                .then(Commands.literal("fail").executes(c->answer(c.getSource().getPlayerOrException(),com.mojang.brigadier.arguments.IntegerArgumentType.getInteger(c,"step"),"FAIL")))
                .then(Commands.literal("skip").executes(c->answer(c.getSource().getPlayerOrException(),com.mojang.brigadier.arguments.IntegerArgumentType.getInteger(c,"step"),"NOT_RUN"))))));
    }
    private void showManual(ServerPlayer p){
        if(manual>=MANUAL.length)return;
        if(manual==3&&!aeroKitGiven){
            aeroKitGiven=true;
            for(String name:List.of("minecraft:oak_planks","minecraft:coal","simulated:physics_assembler","simulated:honey_glue","simulated:red_portable_engine","create:shaft","aeronautics:andesite_propeller","aeronautics:propeller_bearing","create:wrench","minecraft:lever")){
                var item=stack(name);
                if(name.equals("minecraft:oak_planks")||name.equals("minecraft:coal"))item.setCount(32);
                if(!p.getInventory().add(item)&&!item.isEmpty())p.drop(item,false);
            }
        }
        p.sendSystemMessage(Component.literal("QA "+(manual+1)+"/"+MANUAL.length+" · "+MANUAL[manual]).withStyle(net.minecraft.ChatFormatting.GOLD));
        var buttons=Component.empty();
        for(String choice:List.of("pass","fail","skip")){
            String label=choice.equals("pass")?" [ПРОЙДЕНО] ":choice.equals("fail")?" [ОШИБКА] ":" [ПРОПУСТИТЬ] ";
            buttons.append(Component.literal(label).withStyle(style->style
                .withColor(choice.equals("pass")?net.minecraft.ChatFormatting.GREEN:choice.equals("fail")?net.minecraft.ChatFormatting.RED:net.minecraft.ChatFormatting.GRAY)
                .withClickEvent(new ClickEvent(ClickEvent.Action.RUN_COMMAND,"/meridianqa answer "+(manual+1)+" "+choice))));
        }
        p.sendSystemMessage(buttons);
    }
    private int answer(ServerPlayer p,int step,String answer){
        if(!safe(p)||!autoDone||done||step!=manual+1||manual>=MANUAL.length)return 0;
        record("MANUAL",Integer.toString(step),answer);
        p.sendSystemMessage(Component.literal("Ответ "+step+" сохранён: "+answer).withStyle(net.minecraft.ChatFormatting.AQUA));
        if(++manual==MANUAL.length){record("FINISH",Integer.toString(passed.size()));done=true;}
        else showManual(p);
        return 1;
    }
}
