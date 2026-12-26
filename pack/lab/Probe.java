package probe;
import net.neoforged.fml.common.Mod;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.event.server.ServerStartedEvent;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.screens.TitleScreen;
import net.minecraft.world.level.*;
import net.minecraft.world.Difficulty;
import net.minecraft.world.level.levelgen.WorldOptions;
import net.minecraft.world.level.levelgen.presets.WorldPresets;
import dev.ftb.mods.ftbquests.quest.ServerQuestFile;
import dev.ftb.mods.ftbquests.quest.task.ItemTask;
import dev.ftb.mods.ftbquests.quest.reward.ItemReward;
import net.minecraft.core.registries.BuiltInRegistries;
import net.minecraft.world.item.*;
import net.minecraft.world.item.crafting.*;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;
import java.io.*;
import com.mojang.serialization.JsonOps;
@Mod("meridianprobe")
public final class Probe {
 boolean started;
 volatile boolean done;
 int ticks,wait,passed;
 String current="";
 public Probe(){
  if(!Boolean.getBoolean("meridian.test") || !Files.exists(Path.of("Probe.java"))) return;
  NeoForge.EVENT_BUS.addListener(this::tick);
  NeoForge.EVENT_BUS.addListener(this::player);
  NeoForge.EVENT_BUS.addListener(this::server);
 }
 void tick(ClientTickEvent.Post e) {
  var m=Minecraft.getInstance();
  if(!started && m.screen instanceof TitleScreen && m.getOverlay()==null){
   started=true;
   String name="MeridianTest"+System.currentTimeMillis();
   m.createWorldOpenFlows().createFreshLevel(name,new LevelSettings(name,GameType.SURVIVAL,false,Difficulty.NORMAL,false,new GameRules(),WorldDataConfiguration.DEFAULT),new WorldOptions(47111L,true,false),WorldPresets::createNormalWorldDimensions,m.screen);
  }
  if(m.player!=null && m.isPaused() && m.screen!=null)m.setScreen(null);
  if(done && m.level!=null){
   done=false;
   m.level.disconnect();
   m.disconnect();
   m.stop();
  }
 }
 static String id(ItemStack st){return BuiltInRegistries.ITEM.getKey(st.getItem()).toString();}
 static void log(String s){System.out.println("PATHCHECK "+s);}
 void player(net.neoforged.neoforge.event.tick.PlayerTickEvent.Post e){
  if(!(e.getEntity() instanceof net.minecraft.server.level.ServerPlayer u)||done)return;
  u.setInvulnerable(true);
  if(++ticks<25)return;
  var file=ServerQuestFile.INSTANCE;
  var team=file.getOrCreateTeamData(u);
  var list=file.getAllTasks().stream().map(t->(ItemTask)t).sorted(Comparator.comparingLong(t->t.getId())).toList();
  for(var task:list){
   var q=task.getQuest();
   var reward=(ItemReward)q.getRewards().iterator().next();
   if(team.isRewardClaimed(u.getUUID(),reward))continue;
   if(!q.areDependenciesComplete(team))continue;
   if(team.isCompleted(q)){
    team.claimReward(u,reward,false);
    boolean ok=team.isRewardClaimed(u.getUUID(),reward) && u.getInventory().countItem(reward.getItem().getItem())>0;
    log("QUEST "+q.getCodeString()+" "+id(task.getItemStack())+" reward="+id(reward.getItem())+" count="+u.getInventory().countItem(reward.getItem().getItem())+" ok="+ok+" delay="+wait);
    if(!ok){done=true;return;}
    passed++;current="";wait=0;
    continue;
   }
   if(!current.equals(q.getCodeString())){
    current=q.getCodeString();
    u.getInventory().clearContent();
    u.addItem(task.getItemStack().getItem().getDefaultInstance());
    u.inventoryMenu.broadcastChanges();
   }
   if(++wait>100){log("STUCK "+current+" "+id(task.getItemStack()));done=true;}
   return;
  }
  log("FINISHED passed="+passed+" total="+list.size()+" ticks="+ticks);done=true;
 }
 void server(ServerStartedEvent e){
  var s=e.getServer();
  var rm=s.getRecipeManager();
  var access=s.registryAccess();
  var ops=access.createSerializationContext(JsonOps.INSTANCE);
  try(var out=new PrintWriter("recipes.tsv");var tags=new PrintWriter("tags.tsv")){
   BuiltInRegistries.ITEM.getTags().forEach(t->tags.println(t.getFirst().location()+"\t"+t.getSecond().stream().map(h->BuiltInRegistries.ITEM.getKey(h.value()).toString()).collect(Collectors.joining(","))));
   for(var holder:rm.getRecipes()){
    var r=holder.value();String name=holder.id().toString();
    try{
     var data=Recipe.CODEC.encodeStart(ops,r).getOrThrow().toString();
     out.println(name+"\t"+data);
     if(name.startsWith("meridian:")){
      if(r instanceof CraftingRecipe cr){
       var stacks=new ArrayList<ItemStack>();
       for(var a:cr.getIngredients())stacks.add(a.getItems()[0].copy());
       while(stacks.size()<9)stacks.add(ItemStack.EMPTY);
       var grid=CraftingInput.of(3,3,stacks);
       var hit=rm.getRecipeFor(RecipeType.CRAFTING,grid,s.overworld()).orElseThrow();
       var result=hit.value().assemble(grid,access);
       log("CRAFT "+name+" "+hit.id()+" "+id(result)+" "+result.getCount());
      }else {
       var j=com.google.gson.JsonParser.parseString(data).getAsJsonObject();
       java.util.function.Function<String,ItemStack> stack=x->BuiltInRegistries.ITEM.get(net.minecraft.resources.ResourceLocation.parse(x)).getDefaultInstance();
       var level=s.overworld();
       ItemStack result;
       if(name.endsWith(":chip")){
        var v=appeng.blockentity.misc.InscriberRecipes.findRecipe(level,stack.apply("ae2:engineering_processor"),stack.apply("meridian:matrix"),stack.apply("meridian:coil"),true);
        result=v.getResultItem();
       }else{
        RecipeInput in;
        if(j.get("type").getAsString().equals("powah:energizing")){
         var grid=new ArrayList<ItemStack>();grid.add(ItemStack.EMPTY);
         for(var a:j.getAsJsonArray("ingredients"))grid.add(stack.apply(a.getAsJsonObject().get("item").getAsString()));
         while(grid.size()<7)grid.add(ItemStack.EMPTY);
         in=new RecipeInput(){
          public int size(){return grid.size();}
          public ItemStack getItem(int i){return grid.get(i);}
         };
        }else in=new SingleRecipeInput(stack.apply(name.endsWith(":matrix")?"meridian:blank":j.getAsJsonObject("input").get("item").getAsString()));
        if(!((Recipe)r).matches(in,level))throw new Exception("input mismatch");
        result=r.getResultItem(access);
       }
       log("MACHINE "+name+" "+id(result)+" "+result.getCount());
      }
     }
    }catch(Throwable x){log("ERROR "+name+" "+x);}
   }
   log("DUMP "+rm.getRecipes().size());
   for(var line:Files.readAllLines(Path.of("../route-proof.tsv"))){
    String[] a=line.split("\t");
    if(a.length<3 || !a[1].contains(":"))continue;
    try{
     var r=rm.byKey(net.minecraft.resources.ResourceLocation.parse(a[1])).orElseThrow().value();
     if(r instanceof AbstractCookingRecipe || r.getType().toString().matches("mekanism:(crushing|enriching)|create:pressing")){
      var unit=BuiltInRegistries.ITEM.get(net.minecraft.resources.ResourceLocation.parse(a[2].split(" ")[0])).getDefaultInstance();
      unit.setCount(1);
      var in=new SingleRecipeInput(unit);
      while(!((Recipe)r).matches(in,s.overworld()) && unit.getCount()<9)unit.grow(1);
      var hit=(RecipeHolder)rm.getRecipeFor((RecipeType)r.getType(),in,s.overworld()).orElseThrow();
      var actual=((Recipe)hit.value()).getResultItem(access);
      log("PROCESS "+a[1]+" "+hit.id()+" "+id(actual)+" ok="+id(actual).equals(a[0]));
     }
    }catch(Throwable x){log("PROCESS "+a[1]+" ok=false "+x);}
   }
   for(var line:Files.readAllLines(Path.of("grid.txt"))){
    String[] a=line.split(" ");
    try{
     var cells=new ArrayList<ItemStack>();
     for(int i=2;i<a.length;i++)cells.add(BuiltInRegistries.ITEM.get(net.minecraft.resources.ResourceLocation.parse(a[i])).getDefaultInstance());
     var grid=CraftingInput.of(3,3,cells);
     var hit=rm.getRecipeFor(RecipeType.CRAFTING,grid,s.overworld()).orElseThrow();
     var outStack=hit.value().assemble(grid,access);
     log("GRID "+a[0]+" "+hit.id()+" "+id(outStack)+" ok="+(id(outStack).equals(a[1])&&!outStack.isEmpty()));
    }catch(Throwable x){log("GRID "+a[0]+" ok=false "+x);}
   }
  }catch(Exception x){log("ERROR "+x);}
 }
}
