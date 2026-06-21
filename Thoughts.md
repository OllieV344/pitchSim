# Concept

I want an app that can be used to film a Baseball pitcher via phone, and give them an estimation of joint angles, acceleration, and force output, as well as a prediction of pitch velocity. Once I have captured the "Real" movement of the athlete, I would then like to be able to tweak details of the simulation like the timing of joint extensions relative to each other, timing over which extension occurs, how much a joint moves etc. I would then like to get an estimation of the flow on effects of each change, ie if the knee is extended sooner in the delivery, how does that effect the timing/acceleration of the torso laying down, and how in turn does that affect the velocity and trajectory of the ball. the more metrics I can capture and knobs I have to tweak the better. I would also like to be able to do a comparision against opensource mo cap data of other pitchers, filtered by level of play, age, handedness, height etc.

# Technical Requirements

- App must function from single viewpoint, ie one phone recording. 
- Preference would be for web, ios, and android support, though the utmost priority at this stage would be iOS. 
- There should also be the ability to interface with another coaching app that is being developed. Ideally, this is a containerised API that can accept a video and provide at least some of the capabilities, though I am also open to providing some method of exporting importing via some sort of file this would be acceptable.
- There must be a method of adding users to a library. As part of thier profile, their height will be entered, and this can be used as the reference point for any other dimensions.
- Where possible, use opensource libraries, models, and APIs as necessary.
