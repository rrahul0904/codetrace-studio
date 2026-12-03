import java.io.*;
import java.nio.charset.StandardCharsets;

/** Trusted fixture launch wrapper; records bytes written to stdout in the debuggee.
 * No user source instrumentation or host-side polling is used. */
public final class TraceLauncher {
 static final byte[] captured=new byte[10000];
 static int length=0;
 static boolean truncated=false;
 static final PrintStream original=System.out;
 public static void main(String[] args) throws Exception {
  System.setOut(new PrintStream(new OutputStream(){
   @Override public synchronized void write(int b){
    if(length<captured.length)captured[length++]=(byte)b;
    else truncated=true;
    original.write(b);
   }
   @Override public synchronized void write(byte[] b,int off,int len){
    int keep=Math.min(len,captured.length-length);
    System.arraycopy(b,off,captured,length,keep);length+=keep;
    if(keep<len)truncated=true;
    original.write(b,off,len);
   }
   @Override public void flush(){original.flush();}
  },true,StandardCharsets.UTF_8));
  try { Main.main(args); } finally { System.out.flush(); }
 }
}
