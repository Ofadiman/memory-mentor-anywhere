// Find references to ASCII and UTF-16 strings, list them in summary.txt and decompile the referencing functions.
// Args: outDir string1 string2 ...
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.mem.*;
import ghidra.program.model.symbol.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public class FindRefs extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        File out = new File(args[0]);
        out.mkdirs();
        DecompInterface dec = new DecompInterface();
        dec.openProgram(currentProgram);
        Memory mem = currentProgram.getMemory();
        Set<Function> fns = new LinkedHashSet<>();
        try (PrintWriter sum = new PrintWriter(new FileWriter(new File(out, "summary.txt")))) {
            for (int i = 1; i < args.length; i++) {
                for (String kind : new String[] {"ascii", "utf16"}) {
                    byte[] pat = (args[i] + "\0").getBytes(kind.equals("ascii") ? StandardCharsets.US_ASCII : StandardCharsets.UTF_16LE);
                    if (kind.equals("utf16")) pat = Arrays.copyOf(pat, pat.length + 1);
                    Address a = mem.findBytes(currentProgram.getMinAddress(), pat, null, true, monitor);
                    while (a != null) {
                        Reference[] refs = getReferencesTo(a);
                        sum.println("== \"" + args[i] + "\" " + kind + " @ " + a + " refs=" + refs.length);
                        for (Reference r : refs) {
                            Function f = getFunctionContaining(r.getFromAddress());
                            sum.println("   from " + r.getFromAddress() + " in " + (f == null ? "?" : f.getName() + "@" + f.getEntryPoint()));
                            if (f != null) fns.add(f);
                        }
                        a = mem.findBytes(a.add(1), pat, null, true, monitor);
                    }
                }
            }
        }
        for (Function f : fns) {
            try (PrintWriter w = new PrintWriter(new FileWriter(new File(out, f.getEntryPoint().toString() + ".c")))) {
                DecompileResults res = dec.decompileFunction(f, 300, monitor);
                w.println("// " + f.getName() + " @ " + f.getEntryPoint());
                w.println(res.decompileCompleted() ? res.getDecompiledFunction().getC() : "// FAILED");
            }
        }
    }
}
