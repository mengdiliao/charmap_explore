package charmap.experiments;

import charmap.data.DatasetLoader;
import charmap.evaluation.ABCBenchmark;
import java.nio.file.Path;

public final class ABCEvaluator {
    public static void main(String[] args)throws Exception {
        if(args.length!=6)throw new IllegalArgumentException("data_dir output_dir designs.tsv partition_size budget seed");
        long start=System.nanoTime();
        var data=DatasetLoader.load(Path.of(args[0]),Long.parseLong(args[5]));
        new ABCBenchmark(data,Integer.parseInt(args[3]),Integer.parseInt(args[4]),Path.of(args[1]),
                System.nanoTime()-start).run(Path.of(args[2]));
    }
}
