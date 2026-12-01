package charmap;

import charmap.data.DatasetLoader;
import charmap.encoding.CharacterEncoding;
import charmap.evaluation.ABCBenchmark;
import charmap.hashing.HashUtils;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import java.nio.file.*;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;

class ABCBenchmarkTest {
    @TempDir Path temp;

    @Test void weightedCountsAndExactCeilingsMatchBruteForce() throws Exception {
        var stored=List.of("a","ab","ab.com","b.net","z");
        var uniform=List.of("a","a","x","ab","ab.com","zz","b.net");
        var zipf=List.of("ab","ab","ab","a","outside","outside");
        Files.write(temp.resolve("dataset.txt"),stored);
        Files.write(temp.resolve("queries_uniform.txt"),uniform);
        Files.write(temp.resolve("queries_zipf.txt"),zipf);
        var data=DatasetLoader.load(temp,55);
        Path designs=temp.resolve("designs.tsv");
        int[] all={0,1,2,3,-4,-3,-2,-1};
        var design=new LinkedHashMap<String,int[]>();
        var tsv=new StringBuilder("OptimizedBloom\t3\t\n");
        for(int k=1;k<=8;k++){
            int[] p=Arrays.copyOf(all,k);
            design.put("joint"+k,p);
            tsv.append("joint").append(k).append("\t3\t");
            var positions=new StringJoiner(";");
            for(int i:p)positions.add(""+i);
            tsv.append(positions).append("\n");
        }
        tsv.append("uniform_only\t1\t0;-1\n");
        Files.writeString(designs,tsv);
        Path output=temp.resolve("output");
        new ABCBenchmark(data,2,32,output,0).run(designs);
        var lines=Files.readAllLines(output.resolve("results.csv"));
        String[] header=lines.getFirst().split(",",-1);
        assertEquals(39,header.length);
        var index=new HashMap<String,Integer>();
        for(int i=0;i<header.length;i++)index.put(header[i],i);
        int oracleRows=0,jointRows=0;
        for(String line:lines.subList(1,lines.size())){
            String[] row=line.split(",",-1);
            assertEquals(header.length,row.length,line);
            String name=row[index.get("algorithm")],w=row[index.get("workload")];
            var queries=w.equals("uniform")?uniform:zipf;
            assertEquals("0",row[index.get("false_negatives")]);
            assertEquals(queries.size()*3L,Long.parseLong(row[index.get("query_partition_pairs")]));
            if(name.equals("Oracle")){
                oracleRows++;
                assertEquals(queries.stream().filter(stored::contains).count(),Long.parseLong(row[index.get("retained")]));
            }else if(design.containsKey(name)){
                jointRows++;
                int[] pos=design.get(name);
                long exact=0,retained=0,negativeRetained=0;
                for(String query:queries){
                    var tuple=CharacterEncoding.extractCharacters(query,pos);
                    int queryBit=bit(query,pos);
                    for(int i=0;i<data.keys.size();i+=2){
                        boolean e=false,r=false;
                        for(String key:data.keys.subList(i,Math.min(i+2,data.keys.size()))){
                            e|=tuple.equals(CharacterEncoding.extractCharacters(key,pos));
                            r|=queryBit==bit(key,pos);
                        }
                        if(e)exact++;
                        if(r){retained++;if(!stored.contains(query))negativeRetained++;}
                    }
                }
                assertEquals(retained,Long.parseLong(row[index.get("retained")]));
                double expected=100.0*(queries.size()*3L-exact)/(queries.size()*3L);
                assertEquals(expected,Double.parseDouble(row[index.get("exact_joint_pruning_pct")]),1e-8);
                double pruning=Double.parseDouble(row[index.get("pruning_pct")]);
                double loss=Double.parseDouble(row[index.get("hashing_loss_pp")]);
                assertEquals(expected,pruning+loss,2e-8);
                long n=queries.stream().filter(q->!stored.contains(q)).count();
                assertEquals(100.0*(n*3-negativeRetained)/(n*3),Double.parseDouble(row[index.get("negative_pruning_pct")]),1e-8);
                assertEquals(3*32,Long.parseLong(row[index.get("bitmap_payload_bytes")]));
            }else if(name.equals("uniform_only"))assertEquals("uniform",w);
        }
        assertEquals(2,oracleRows);
        assertEquals(16,jointRows);
        assertEquals(22,lines.size()); // header + 2 Oracle + 2 Bloom + 16 joint + 1 single-workload
    }
    private int bit(String s,int[] pos){
        long h=HashUtils.FNV_OFFSET;
        for(int i:pos)h=HashUtils.fnv1aStep(h,CharacterEncoding.ch(s,i));
        return HashUtils.hashToBit(h,0,256);
    }
}
