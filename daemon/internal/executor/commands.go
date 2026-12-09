package executor

func KillFullMatching(pattern string) Command {
	return Command{
		Path:    "/usr/bin/pkill",
		Args:    []string{"-f", "--", pattern},
		OKCodes: []int{0},
	}
}

func SetPassword(password string) Command {
	return Command{
		Path:    "/Applications/RustDesk.app/Contents/MacOS/RustDesk",
		Args:    []string{"--password", password},
		OKCodes: []int{0},
	}
}

func GetRemoteID() Command {
	return Command{
		Path:    "/Applications/RustDesk.app/Contents/MacOS/RustDesk",
		Args:    []string{"--get-id"},
		OKCodes: []int{0},
	}
}
