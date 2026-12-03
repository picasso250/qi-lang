package main

import (
	"errors"
	"fmt"
	"os"
)

type FetchError struct{ kind string }

func (e FetchError) Error() string { return e.kind }
func get(path string) (string, error) {
	if path == "missing" {
		return "", FetchError{"missing"}
	}
	if path == "denied" {
		return "", FetchError{"denied"}
	}
	return "data:" + path, nil
}
func load(path string) (string, error) { return get(path) }
func main() {
	value, err := load(os.Args[1])
	if err == nil {
		fmt.Println("OK:" + value)
		return
	}
	var failure FetchError
	if errors.As(err, &failure) {
		fmt.Println("ERR:" + failure.kind)
	} else {
		panic(err)
	}
}
