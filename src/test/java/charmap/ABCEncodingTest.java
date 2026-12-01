package charmap;

import charmap.encoding.CharacterEncoding;
import org.junit.jupiter.api.Test;
import java.util.HashSet;
import static org.junit.jupiter.api.Assertions.*;

class ABCEncodingTest {
    @Test void exactEightPositionsRoundTrip() {
        int[] p={0,1,2,3,4,5,6,7};
        for(String s:new String[]{"", "a", "abcdefgh", "\u007f\u007f\u007f\u007f\u007f\u007f\u007f\u007f"}) {
            long token=CharacterEncoding.exactToken(s,p);
            assertTrue(token>=0);
            assertEquals(CharacterEncoding.extractCharacters(s,p),CharacterEncoding.decodeToken(token,8,129));
        }
    }
    @Test void missingDistinctFromAsciiAndLocation(){
        var values=new HashSet<Long>();
        for(int i=0;i<128;i++)assertTrue(values.add(CharacterEncoding.exactToken(String.valueOf((char)i),new int[]{0})));
        assertTrue(values.add(CharacterEncoding.exactToken("",new int[]{0})));
        assertNotEquals(CharacterEncoding.exactToken("a",new int[]{0,1}),CharacterEncoding.exactToken("a",new int[]{1,0}));
    }
}
