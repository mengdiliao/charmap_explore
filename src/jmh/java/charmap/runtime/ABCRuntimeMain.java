package charmap.runtime;

import org.openjdk.jmh.runner.Runner;
import org.openjdk.jmh.runner.options.*;
import org.openjdk.jmh.results.format.ResultFormatType;
import java.nio.file.*;
import java.util.*;

/** One JMH run per unique design/operation; JSON contains all measured fork/iteration scores. */
public final class ABCRuntimeMain {
    public static void main(String[] args)throws Exception{
        if(args.length!=10)throw new IllegalArgumentException("data designs output P B seed forks warmup iterations heap");
        Path data=Path.of(args[0]).toAbsolutePath(),manifest=Path.of(args[1]),out=Path.of(args[2]);
        int forks=Integer.parseInt(args[6]),warmup=Integer.parseInt(args[7]),iterations=Integer.parseInt(args[8]);
        if(forks<1||warmup<1||iterations<1)throw new IllegalArgumentException("Positive fork/iteration counts required");
        Files.createDirectories(out);
        for(String line:Files.readAllLines(manifest)){
            if(line.isBlank())continue;
            String[] f=line.split("\t",-1);
            // id, operation, design spec, workload, expected retained count
            if(f.length!=5||!f[0].matches("[A-Za-z0-9_]+")||!Set.of("construction","pruning").contains(f[1]))
                throw new IllegalArgumentException("Bad runtime manifest line "+line);
            String filename=f[0]+"_"+f[1]+(f[1].equals("pruning")?"_"+f[3]:"")+".json";
            Path dest=out.resolve(filename);
            if(Files.exists(dest))throw new IllegalArgumentException("Refusing to overwrite "+dest);
            ChainedOptionsBuilder options=new OptionsBuilder()
                .include("^"+ABCRuntimeBenchmark.class.getName()+"\\."+f[1]+"$")
                .param("dataDir",data.toString()).param("design",f[2])
                .param("partitionSize",args[3]).param("budget",args[4]).param("seed",args[5])
                .forks(forks).warmupIterations(warmup).measurementIterations(iterations)
                .jvmArgs("-Xms"+args[9],"-Xmx"+args[9]).shouldFailOnError(true)
                .resultFormat(ResultFormatType.JSON).result(dest.toString());
            if(f[1].equals("pruning")){
                if(!Set.of("uniform","zipf").contains(f[3]))throw new IllegalArgumentException("Bad workload");
                options.param("workload",f[3]).param("expectedRetained",f[4]);
            }
            new Runner(options.build()).run();
        }
    }
}
