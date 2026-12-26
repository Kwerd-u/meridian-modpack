package workshop;
import net.neoforged.fml.common.Mod;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.registries.DeferredRegister;

@Mod("meridian")
public final class Meridian {
    public Meridian(IEventBus bus) {
        var items = DeferredRegister.createItems("meridian");
        for (String id : "blank matrix coil lens chip heart crown".split(" ")) {
            items.registerSimpleItem(id);
        }
        items.register(bus);
    }
}
