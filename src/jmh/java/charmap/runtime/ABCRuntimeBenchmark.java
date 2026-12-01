package charmap.runtime;

import charmap.data.PartitionLayout;
import charmap.hashing.HashUtils;
import charmap.statistics.*;
import org.openjdk.jmh.annotations.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.TimeUnit;

/** Full-file single-shot timing: one build or one complete occurrence-order query pass per invocation. */
@BenchmarkMode(Mode.SingleShotTime)
@OutputTimeUnit(TimeUnit.SECONDS)
@Threads(1)
public class ABCRuntimeBenchmark {
    private static ArrayList<String> keys(String path,long seed)throws Exception {
        var keys=new ArrayList<>(Files.readAllLines(Path.of(path,"dataset.txt"),StandardCharsets.US_ASCII));
        if(keys.isEmpty())throw new IllegalArgumentException("Empty dataset");
        PartitionLayout.shuffle(keys,seed);
        return keys;
    }
    private static int[] positions(String spec) {
        if(spec.equals("Bloom"))return new int[0];
        int[] p=Arrays.stream(spec.split(";")).mapToInt(Integer::parseInt).toArray();
        if(p.length<1||p.length>8||Arrays.stream(p).distinct().count()!=p.length||
            Arrays.stream(p).anyMatch(x->x< -16||x>15))throw new IllegalArgumentException("Invalid positions: "+spec);
        return p;
    }
    static BitmapStatistic build(List<String> keys,int p,int b,int[] pos){
        int np=(keys.size()+p-1)/p,nw=(np+63)/64;
        boolean bloom=pos.length==0;
        BitmapStatistic c=bloom?new BloomFilter("bloom",b,BloomFilter.optimalK(p,b),nw):
            new JointCharacterMap("joint","joint",b,0,0,nw,pos);
        for(int i=0;i<keys.size();i++){
            String key=keys.get(i);
            c.add(key,bloom?HashUtils.fnv1a(key):0,i/p);
        }
        return c;
    }
    static long prune(BitmapStatistic c,List<String> queries,int[] offsets){
        long retained=0;
        boolean bloom=c.kind.equals("bloom");
        for(String key:queries){
            long hash=bloom?HashUtils.fnv1a(key):0;
            for(int j=0;j<c.k;j++)offsets[j]=c.bit(key,hash,j)*c.nw;
            for(int word=0;word<c.nw;word++){
                long bits=-1L;
                for(int off:offsets)bits&=c.post[off+word];
                retained+=Long.bitCount(bits);
            }
        }
        return retained;
    }
    @State(Scope.Benchmark)
    public static class BuildState {
        @Param({"."}) public String dataDir;
        @Param({"Bloom"}) public String design;
        @Param({"8000"}) public int partitionSize;
        @Param({"512"}) public int budget;
        @Param({"55"}) public long seed;
        List<String> stored;
        int[] pos;
        @Setup(Level.Trial) public void setup()throws Exception{
            stored=keys(dataDir,seed);pos=positions(design);
        }
    }
    @State(Scope.Benchmark)
    public static class QueryState {
        @Param({"."}) public String dataDir;
        @Param({"Bloom"}) public String design;
        @Param({"8000"}) public int partitionSize;
        @Param({"512"}) public int budget;
        @Param({"55"}) public long seed;
        @Param({"uniform"}) public String workload;
        @Param({"0"}) public long expectedRetained;
        List<String> queries;
        BitmapStatistic statistic;
        int[] offsets;
        @Setup(Level.Trial) public void setup()throws Exception{
            if(!Set.of("uniform","zipf").contains(workload))throw new IllegalArgumentException("Invalid workload");
            statistic=build(keys(dataDir,seed),partitionSize,budget,positions(design));
            // Preserve occurrence order and repetitions. No file I/O or frequency compression in the timer.
            queries=Files.readAllLines(Path.of(dataDir,"queries_"+workload+".txt"),StandardCharsets.US_ASCII);
            if(queries.isEmpty())throw new IllegalArgumentException("Empty workload");
            offsets=new int[statistic.k];
            long retained=prune(statistic,queries,offsets);
            if(retained!=expectedRetained)throw new IllegalStateException("Full-pass count mismatch: "+retained+" vs "+expectedRetained);
        }
    }
    @Benchmark public BitmapStatistic construction(BuildState s){
        return build(s.stored,s.partitionSize,s.budget,s.pos);
    }
    @Benchmark public long pruning(QueryState s){
        return prune(s.statistic,s.queries,s.offsets);
    }
}
