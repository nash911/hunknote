# Records docs/assets/compose-demo.gif with VHS: https://github.com/charmbracelet/vhs
# Run from the project root:
#   scripts/demo/setup.sh && vhs scripts/demo/demo.tape

Output docs/assets/compose-demo.gif

Require hunknote

Set Shell "bash"
Set FontSize 20
Set Width 1200
Set Height 760
Set Padding 24
Set Theme "Catppuccin Mocha"
Set TypingSpeed 45ms

Hide
Type "cd /tmp/shortlinks && hunknote style set conventional --repo && export PS1='$ ' && clear"
Enter
Sleep 500ms
Show

Type "# One pile of mixed changes, straight from a coding agent"
Enter
Type "git status --short"
Enter
Sleep 3s

# Show the plan without the message previews. sed reads to the end, so hunknote is
# never cut off (head would close the pipe early and stop it).
Type "clear"
Enter
Type "hunknote compose | sed '/Commit Message Previews/,$d'"
Sleep 500ms
Enter
Wait+Screen@90s /Proposed commit stack/
Sleep 6s

# The plan is cached, so this creates exactly the commits shown above
Type "hunknote compose --commit --yes > /dev/null"
Sleep 500ms
Enter
Wait+Screen@90s /New commits:/
Sleep 3s

Type "clear && git log --oneline --stat --format='%n%C(yellow)%s' -n 5"
Enter
Sleep 7s
