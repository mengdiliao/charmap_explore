package charmap;

import charmap.hashing.HashUtils;
import charmap.serialization.MetadataSerializer;
import charmap.statistics.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;

/** Regression against the pre-refactor bitmap loops, including partial final words. */
class StatisticOperationsTest {
    @TempDir Path temp;

    @Test void constructionAndPruningMatchPreviousImplementation() throws Exception {
        var keys=new ArrayList<String>();
        for(int i=0;i<259;i++)keys.add(i==0?"a":"key-"+i+".example");
        var queries=new ArrayList<>(keys);
        queries.addAll(List.of("a","a","","missing.example","key-999.example"));
        // P=2 exercises >128 partitions and padding; P=64/B=8 exercises k=1 Bloom.
        for(int[] setup:new int[][]{{2,8},{2,32},{64,8}}){
            int p=setup[0],budget=setup[1],np=(keys.size()+p-1)/p,nw=(np+63)/64;
            for(int[] pos:new int[][]{ {},{0},{0,-1},{0,1,-1},{0,1,-2,-1},
                    {0,1,2,-2,-1},{0,1,2,3,-2,-1},{0,1,2,3,4,-2,-1},
                    {0,1,2,3,4,5,-2,-1} }){
                boolean bloom=pos.length==0;
                BitmapStatistic old=bloom?new BloomFilter("bloom",budget,BloomFilter.optimalK(p,budget),nw):
                    new JointCharacterMap("joint","joint",budget,0,0,nw,pos);
                for(int i=0;i<keys.size();i++){
                    String key=keys.get(i);
                    old.add(key,bloom?HashUtils.fnv1a(key):0,i/p);
                }
                BitmapStatistic actual=StatisticOperations.build(keys,p,budget,pos);
                assertEquals(old.k,actual.k);
                assertEquals(old.schema(),actual.schema());
                assertArrayEquals(old.post,actual.post);
                String name=bloom?"OptimizedBloom":"JointCM";
                Path before=temp.resolve("before.bin"),after=temp.resolve("after.bin");
                long beforeBytes=MetadataSerializer.write(before,np,nw,budget,name,new BitmapStatistic[]{old});
                long afterBytes=MetadataSerializer.write(after,np,nw,budget,name,new BitmapStatistic[]{actual});
                assertEquals(beforeBytes,afterBytes);
                assertArrayEquals(Files.readAllBytes(before),Files.readAllBytes(after));
                int[] offsets=new int[actual.k];
                for(String query:queries){
                    StatisticOperations.prepareOffsets(actual,bloom,query,offsets);
                    long hash=bloom?HashUtils.fnv1a(query):0;
                    long expectedCount=0,actualCount=0;
                    for(int word=0;word<nw;word++){
                        long expected=-1L;
                        for(int j=0;j<old.k;j++)expected&=old.post[old.bit(query,hash,j)*nw+word];
                        long result=StatisticOperations.retainedWord(actual,offsets,word);
                        assertEquals(expected,result);
                        expectedCount+=Long.bitCount(expected);
                        actualCount+=Long.bitCount(result);
                    }
                    assertEquals(expectedCount,actualCount);
                    int index=keys.indexOf(query);
                    if(index>=0){
                        int pid=index/p;
                        assertNotEquals(0L,StatisticOperations.retainedWord(actual,offsets,pid/64)&(1L<<(pid%64)));
                    }
                }
            }
        }
    }
}
