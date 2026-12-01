package charmap.statistics;

import charmap.hashing.HashUtils;
import java.util.List;

/** Shared ABC/JMH primitives. The callers own workload iteration, timing and diagnostics. */
public final class StatisticOperations {
    private StatisticOperations() {}

    /** Build over the already shuffled keys; empty positions denotes optimized Bloom. */
    public static BitmapStatistic build(List<String> keys,int p,int b,int[] positions){
        int np=(keys.size()+p-1)/p,nw=(np+63)/64;
        boolean bloom=positions.length==0;
        BitmapStatistic c=bloom?new BloomFilter("bloom",b,BloomFilter.optimalK(p,b),nw):
            new JointCharacterMap("joint","joint",b,0,0,nw,positions);
        for(int i=0;i<keys.size();i++){
            String key=keys.get(i);
            c.add(key,bloom?HashUtils.fnv1a(key):0,i/p);
        }
        return c;
    }

    /** Reuse caller-owned scratch space; do not allocate for each query. */
    public static void prepareOffsets(BitmapStatistic c,boolean bloom,String key,int[] offsets){
        long hash=bloom?HashUtils.fnv1a(key):0;
        for(int j=0;j<c.k;j++)offsets[j]=c.bit(key,hash,j)*c.nw;
    }

    /** Intersect the transposed postings for one word of partition bits. */
    public static long retainedWord(BitmapStatistic c,int[] offsets,int word){
        long bits=-1L;
        for(int off:offsets)bits&=c.post[off+word];
        return bits;
    }
}
