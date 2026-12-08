// Decompile the functions containing the given addresses, one file per function, with their callers.
// Args: outDir addr1 addr2 ...
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import java.io.*;

public class Decomp extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        File out = new File(args[0]);
        out.mkdirs();
        DecompInterface dec = new DecompInterface();
        dec.openProgram(currentProgram);
        for (int i = 1; i < args.length; i++) {
            Address a = toAddr(args[i]);
            Function fn = getFunctionContaining(a);
            if (fn == null) fn = createFunction(a, null);
            if (fn == null) { println("no function at " + args[i]); continue; }
            try (PrintWriter w = new PrintWriter(new FileWriter(new File(out, fn.getEntryPoint().toString() + ".c")))) {
                w.println("// " + fn.getName() + " @ " + fn.getEntryPoint());
                w.print("// callers:");
                for (Reference r : getReferencesTo(fn.getEntryPoint())) {
                    Function c = getFunctionContaining(r.getFromAddress());
                    w.print(" " + r.getFromAddress() + "(" + (c == null ? "?" : c.getEntryPoint()) + "," + r.getReferenceType() + ")");
                }
                w.println();
                DecompileResults res = dec.decompileFunction(fn, 300, monitor);
                w.println(res.decompileCompleted() ? res.getDecompiledFunction().getC() : "// FAILED: " + res.getErrorMessage());
            }
        }
    }
}
