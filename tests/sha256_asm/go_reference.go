package main

import (
    "crypto/sha256"
    "fmt"
    "os"
    "strconv"
    "time"
)

func main() {
    if len(os.Args) != 3 { panic("usage <file> <reps>") }
    input, err := os.ReadFile(os.Args[1])
    if err != nil { panic(err) }
    reps, err := strconv.Atoi(os.Args[2])
    if err != nil || reps < 1 { panic("reps") }
    start := time.Now()
    var output [32]byte
    for i := 0; i < reps; i++ {
        output = sha256.Sum256(input)
    }
    fmt.Printf("sha256=%x\nelapsed_ns=%d\n", output, time.Since(start).Nanoseconds())
}
