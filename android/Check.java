package org.fe9rekindled.installer;
import java.io.*;
class Check {
    public static void main(String[] args) throws Exception {
        if(!Patch.needsConfirmation(0) || !Patch.needsConfirmation(43133) ||
           Patch.needsConfirmation(43134) || Patch.needsConfirmation(43135))
            throw new AssertionError("version policy");
        try(FileInputStream game=new FileInputStream(args[0]);InputStream ops=new FileInputStream(args[1])){
            Patch.verify(game);
            Patch.generate(game,ops,new File(args[2]),Patch.Edition.valueOf(args[3]));
        }
    }
}
