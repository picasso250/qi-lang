// Same API-level AES-GCM Seal benchmark, using only Go standard-library public APIs.
package main
import (
 "crypto/aes"
 "crypto/cipher"
 "encoding/hex"
 "fmt"
 "os"
 "strconv"
 "time"
)
func main() {
 if len(os.Args)!=3 {panic("usage: file reps")}
 data,err:=os.ReadFile(os.Args[1]);if err!=nil {panic(err)}
 reps,err:=strconv.Atoi(os.Args[2]);if err!=nil || reps<1 {panic("invalid reps")}
 key:=make([]byte,16); for i:=range key {key[i]=byte(i*11+7)}
 nonce:=make([]byte,12);for i:=range nonce{nonce[i]=byte(i*13+9)}
 aad:=[]byte("qi-independent-aes-gcm")
 block,err:=aes.NewCipher(key);if err!=nil {panic(err)}
 g,err:=cipher.NewGCM(block);if err!=nil {panic(err)}
 var result []byte
 start:=time.Now()
 for i:=0;i<reps;i++ {result=g.Seal(nil,nonce,data,aad)}
 ns:=time.Since(start).Nanoseconds()
 fmt.Printf("tag=%s\nelapsed_ns=%d\n",hex.EncodeToString(result[len(result)-16:]),ns)
}
