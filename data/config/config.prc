load-display pandadx9
#load-display pandagl
aux-display pandagl

#win-origin 50 50
win-size 1024 768

model-path      .
sound-path      .
texture-path    .

default-model-extension .egg

text-encoding utf8

# These set the minimum requirements for the framebuffer.

# depth-bits 16
# color-bits 32
# alpha-bits 8
# stencil-bits 0
# multisamples 0

framebuffer-hardware t
framebuffer-software f

sync-video f

# cull-bin transparent_ftb 35 front_to_back

notify-level fatal
# notify-level-png spam
default-directnotify-level warning
# task-timer-verbose t

show-buffers f

#window-type none

textures-power-2 None

record-gui-creation-stack 0

egg-object-type-seqslow           <Switch> { 1 } <Scalar> fps { 0.1 }
egg-object-type-seqmedium           <Switch> { 1 } <Scalar> fps { 0.2 }
egg-object-type-seqfast           <Switch> { 1 } <Scalar> fps { 1.0 }
egg-object-type-switch			<Switch> { 1 }

#flatten-collision-nodes t

#transform-cache 0

show-vertex-animation 0
hardware-animated-vertices f

#multi-sleep 0
#client-sleep 0.001
loader_num_threads 1
loader-thread-priority high
loader_thread_frame_budget 0.004
premunge-data f

empty-node-path deprecated

http-timeout 100
http-connect-timeout 50
downloader-frequency 0.05
http-write-attempts 30

