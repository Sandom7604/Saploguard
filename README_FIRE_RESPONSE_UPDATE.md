# Fire response update

- Removed Python-side MP3 alarm playback and the `playsound3` dependency.
- The Arduino buzzer now follows the fire sensor input and switches off when the input clears.
- A continuous active-LOW fire sensor signal must remain present for 5 seconds before the pump response begins.
- The pump then runs in 3-second hardware-limited pulses, with a 1-second pause between pulses while the sensor remains active.
- The Arduino continuously rechecks the fire input; when it returns HIGH, the pump stops and the fire-confirmed state clears.
- This is an educational sensor demonstration only. Do not use the pump or this project to fight a real fire. Water must never be applied to electrical or oil fires. Use certified alarms and follow emergency procedures.
