// Independent correctness oracle using only Go's PUBLIC crypto/cipher API.
// Qi AES/GCM implementation was already written without reading any Go implementation.
package main
import (
 "crypto/aes"
 "crypto/cipher"
 "encoding/hex"
 "fmt"
 "os"
)
func main() {
 if len(os.Args)!=5 { panic("key nonce aad plaintext (hex)") }
 toBytes:=func(s string) []byte { b,err:=hex.DecodeString(s);if err!=nil{panic(err)};return b }
 k,n,a,p:=toBytes(os.Args[1]),toBytes(os.Args[2]),toBytes(os.Args[3]),toBytes(os.Args[4])
 block,err:=aes.NewCipher(k);if err!=nil{panic(err)}
 aead,err:=cipher.NewGCM(block);if err!=nil{panic(err)}
 sealed:=aead.Seal(nil,n,p,a)
 fmt.Println(hex.EncodeToString(sealed))
}
