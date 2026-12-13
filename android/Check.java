package org.fe9rekindled.installer;
import java.io.*;
class Check {
    public static void main(String[] args) throws Exception {
        try(FileInputStream game=new FileInputStream(args[0]);InputStream ops=new FileInputStream(args[1])){
            Patch.verify(game);
            Patch.generate(game,ops,new File(args[2]));
        }
    }
}
