package main

import (
	"fmt"
	"os"
	"strconv"
)

func main() {
	n, _ := strconv.ParseInt(os.Args[1], 10, 64)
	var total int64
	for i := int64(0); i <= n; i++ {
		if i%2 == 0 {
			total += i
		}
	}
	fmt.Println(total)
}
