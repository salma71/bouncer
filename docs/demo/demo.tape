# Records docs/assets/demo.gif. Run from the repo root:  vhs docs/demo/demo.tape
# See docs/demo/README.md. Needs vhs (brew install vhs), which brings ttyd and ffmpeg.
Output docs/assets/demo.gif

Set Shell "bash"
Set FontSize 16
Set Width 1100
Set Height 540
Set Padding 16
Set Theme "Dracula"
Set TypingSpeed 60ms
Set Framerate 12

Hide
Type "export PS1='$ ' PROMPT_COMMAND='' HISTFILE=/dev/null && clear"
Enter
Sleep 500ms
Show

Sleep 1s
Type "bash docs/demo/play.sh"
Sleep 800ms
Enter
Sleep 71s
