package main

import (
	"fmt"
	"os"
	"strconv"
	"strings"
)

func main() {
	var total int64
	for _, item := range strings.Split(os.Args[1], ",") {
		n, err := strconv.ParseInt(item, 10, 64)
		if err == nil {
			total += n
		}
	}
	fmt.Println(total)
}
