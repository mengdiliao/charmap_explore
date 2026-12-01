package charmap.evaluation;

import charmap.data.LoadedData;
import charmap.data.PartitionLayout;
import charmap.hashing.HashUtils;
import charmap.serialization.MetadataSerializer;
import charmap.statistics.*;
import java.nio.file.*;
import java.io.*;
import java.util.*;

/** One statistic at a time: timings exclude offline exact diagnostics and serialization. */
public final class ABCBenchmark {
    private final LoadedData d;
    private final int p,b,np,nw;
    private final Path out;
    private final long loadNs,partitionNs;
    public ABCBenchmark(LoadedData d,int p,int b,Path out,long loadNs) {
        if(p<1||b<1||b%8!=0)throw new IllegalArgumentException("Invalid partition/budget");
        this.d=d;this.p=p;this.b=b;this.out=out;this.loadNs=loadNs;
        np=(d.keys.size()+p-1)/p;nw=(np+63)/64;
        long start=System.nanoTime();PartitionLayout.partition(d,p);partitionNs=System.nanoTime()-start;
    }
    private record Design(String id,int mask,int[] positions){}
    private List<Design> designs(Path path)throws IOException {
        var result=new ArrayList<Design>();var ids=new HashSet<String>();
        for(String line:Files.readAllLines(path)){
            if(line.isBlank())continue;
            String[] f=line.split("\t",-1);
            if(f.length!=3||!f[0].matches("[A-Za-z0-9_]+")||!ids.add(f[0]))
                throw new IOException("Invalid design row: "+line);
            int mask=Integer.parseInt(f[1]);
            if(mask<1||mask>3)throw new IOException("Invalid workload mask");
            int[] pos=f[2].isEmpty()?new int[0]:Arrays.stream(f[2].split(";")).mapToInt(Integer::parseInt).toArray();
            if(f[0].equals("OptimizedBloom")){
                if(pos.length!=0)throw new IOException("Bloom must have no positions");
            }else if(f[0].equals("Oracle")||pos.length<1||pos.length>8||
                Arrays.stream(pos).distinct().count()!=pos.length||
                Arrays.stream(pos).anyMatch(x->x< -16||x>15))throw new IOException("Invalid positions: "+line);
            result.add(new Design(f[0],mask,pos));
        }
        return result;
    }
    private static double sec(long ns){return ns/1e9;}
    public void run(Path path)throws IOException{
        var designs=designs(path);
        Files.createDirectory(out);
        try(var csv=ResultWriter.writer(out.resolve("results.csv"))){
            csv.println("workload,algorithm,positions,character_count,partition_size,budget_bytes,nominal_bpk,partitions,dataset_rows,queries,global_positive,global_negative,query_partition_pairs,oracle_retained,retained,false_positive_pairs,false_negatives,pruning_pct,positive_pruning_pct,negative_pruning_pct,exact_joint_pruning_pct,projection_loss_pp,hashing_loss_pp,mean_token_ndv,mean_saturation_pct,collision_excess_pct,bloom_k,metadata_total_bytes,bitmap_payload_bytes,shared_metadata_bytes,actual_bpk,construction_seconds,pruning_seconds,diagnostics_seconds,correctness_seconds,serialization_seconds,distinct_queries_evaluated,load_seconds,partition_seconds");
            for(int w=0;w<2;w++){
                long q=d.queries[w],positive=d.positive[w],negative=q-positive,pairs=q*np;
                ResultWriter.row(csv,LoadedData.WORK[w],"Oracle","","",p,b,8.0*b/p,np,d.keys.size(),q,positive,negative,pairs,positive,positive,0,0,
                    ResultWriter.pct(pairs-positive,pairs),positive==0?"":ResultWriter.pct(positive*np-positive,positive*np),negative==0?"":100.0,
                    "","","","","","","","","","","","","","","","","",sec(loadNs),sec(partitionNs));
            }
            for(Design design:designs){evaluate(design,csv);csv.flush();}
            if(csv.checkError())throw new IOException("CSV write failed");
        }
    }
    private void evaluate(Design design,PrintWriter csv)throws IOException{
        boolean bloom=design.id.equals("OptimizedBloom");
        long start=System.nanoTime();
        BitmapStatistic c=bloom?new BloomFilter("bloom",b,BloomFilter.optimalK(p,b),nw):
            new JointCharacterMap("joint","joint",b,0,0,nw,design.positions);
        for(int i=0;i<d.keys.size();i++){
            String s=d.keys.get(i);c.add(s,bloom?HashUtils.fnv1a(s):0,i/p);
        }
        long build=System.nanoTime()-start;
        start=System.nanoTime();
        long meta=MetadataSerializer.write(out.resolve(design.id+".bin"),np,nw,b,bloom?"OptimizedBloom":"JointCM",new BitmapStatistic[]{c});
        long serialization=System.nanoTime()-start;
        // Benchmark each requested workload independently; frequency compression preserves exact counts.
        long[] retained=new long[2],negRetained=new long[2],fn=new long[2],pruneNs=new long[2],distinct=new long[2];
        int[] offsets=new int[c.k];
        for(int w=0;w<2;w++){
            if((design.mask&(1<<w))==0)continue;
            start=System.nanoTime();
            for(var entry:d.records.entrySet()){
                var rec=entry.getValue();long freq=rec.freq[w];if(freq==0)continue;
                distinct[w]++;
                String key=entry.getKey();long hash=bloom?HashUtils.fnv1a(key):0;
                for(int j=0;j<c.k;j++)offsets[j]=c.bit(key,hash,j)*nw;
                long count=0;boolean present=false;
                for(int word=0;word<nw;word++){
                    long bits=-1L;for(int off:offsets)bits&=c.post[off+word];
                    count+=Long.bitCount(bits);
                    if(rec.pid>=0&&word==rec.pid/64)present=(bits&(1L<<(rec.pid%64)))!=0;
                }
                retained[w]+=freq*count;
                if(rec.pid<0)negRetained[w]+=freq*count;
                else if(!present)fn[w]+=freq;
            }
            pruneNs[w]=System.nanoTime()-start;
            if(fn[w]!=0)throw new IllegalStateException("False negative: "+design.id+" "+LoadedData.WORK[w]);
        }
        // Full stored-key check, including keys not observed in either workload.
        start=System.nanoTime();
        for(int i=0;i<d.keys.size();i++){
            String key=d.keys.get(i);int pid=i/p;long h=bloom?HashUtils.fnv1a(key):0;
            for(int j=0;j<c.k;j++)if((c.post[c.bit(key,h,j)*nw+pid/64]&(1L<<(pid%64)))==0)
                throw new IllegalStateException("Stored-key false negative: "+design.id);
        }
        long correctness=System.nanoTime()-start;
        start=System.nanoTime();JointDiagnostics.collect(c,d,p);long diagnostic=System.nanoTime()-start;
        long payload=(long)np*b;
        for(int w=0;w<2;w++){
            if((design.mask&(1<<w))==0)continue;
            long q=d.queries[w],positive=d.positive[w],negative=q-positive,pairs=q*np,ret=retained[w];
            if(ret<positive||ret>pairs||(!bloom&&(c.exact[w]<positive||c.exact[w]>ret)))
                throw new IllegalStateException("Invalid pruning/ceiling: "+design.id);
            ResultWriter.row(csv,LoadedData.WORK[w],design.id,bloom?"":ResultWriter.positions(design.positions),
                bloom?"":design.positions.length,p,b,8.0*b/p,np,d.keys.size(),q,positive,negative,pairs,positive,ret,ret-positive,fn[w],
                ResultWriter.pct(pairs-ret,pairs),positive==0?"":ResultWriter.pct(positive*np-(ret-negRetained[w]),positive*np),
                negative==0?"":ResultWriter.pct(negative*np-negRetained[w],negative*np),
                bloom?"":ResultWriter.pct(pairs-c.exact[w],pairs),
                bloom?"":ResultWriter.pct(c.exact[w]-positive,pairs),
                bloom?"":ResultWriter.pct(ret-c.exact[w],pairs),
                (double)c.ndv/np,ResultWriter.pct(c.occupied,(long)b*8*np),
                c.k==1?ResultWriter.pct(c.ndv-c.occupied,c.ndv):"",bloom?c.k:"",
                meta,payload,meta-payload,8.0*meta/d.keys.size(),sec(build),sec(pruneNs[w]),sec(diagnostic),sec(correctness),sec(serialization),
                distinct[w],sec(loadNs),sec(partitionNs));
        }
    }
}
