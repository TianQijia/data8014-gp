# DATA8014 Topic 4.6b — 8-Minute Spoken Script (Plain Everyday English)

## Slide 1
Hi everyone. Today Qijia and I are presenting Topic 4.6b: Do Intermediate Execution Steps Improve Compositional Generalization?

Simply put, if a model learns basic operations during training, does writing intermediate steps really help it combine them in unseen ways at test time?

## Slide 2
Large language models often use a scratchpad or Chain-of-Thought to write intermediate states before the final answer.

We want to know whether those intermediate states themselves are truly useful, because there are three other explanations.

First, writing more steps makes the sequence longer, giving the Transformer more computation steps without actually using the state content.

Second, training sequences may share the exact same input-output behavior as the test combination, so the model solves it by memory and leaves the steps unused.

Third, training supervision may teach the model to write reasonable-looking steps, while its final answer still reads the initial input directly.

[Click]
To test this cleanly, we build controlled symbolic tasks—string transformations and modulo-7 registers—where we can check every state and every function exactly.

## Slide 3
Here is our main string task. We use equal-length strings over four letters—a, b, c, and d—and three simple operations.

R reverses the whole string. T moves the first letter to the end. And C changes every adjacent "ba" pair into "bb" at the same time.

[Click]
A program runs one to four operations in order. For example, T then C then R turns input s0 into s1, then s2, and finally the answer y.

## Slide 4
On the left is our network. Every experiment uses the same 0.83-million-parameter, 4-layer causal Transformer, trained from scratch with standard next-token prediction loss.

On the right are our three training modes on the exact same inputs. Direct is the natural baseline: given the input string and operations, it predicts only the final answer y.

[Click]
State adds step-by-step supervision: the model writes every intermediate string—s1, then s2—before y.

[Click]
Third, Filler replaces every intermediate string with "#" symbols of the exact same length, checking whether extra compute tokens alone help.

## Slide 5
Next, how do we split training and testing? First, we list all 120 operation sequences of length 1 to 4.

[Click]
In this closed world, different sequences can produce the exact same output on all inputs. Here, same color means the exact same function—like TC and RRTC, or TRTC and RC.

[Click]
To test compositional generalization, we must test an unseen operation pair. So our training set teaches R, T, and C well, but never includes R followed right by C. All sequences with RC—inside the red boxes—form our unseen test set, we drop TRTC so the model cannot cheat, and the unboxed ones form our training set.

## Slide 6
Keeping the model and data fixed, we tested different positional encodings—the highlighted block on the left.

[Click]
At first, we used 1D absolute positional encoding, and State got only 53.2 percent, almost the same as "#" Filler. Other 1D encodings with extra priors also stayed low or unstable across seeds.

When we switched to 2D positional encoding, unseen RC accuracy jumped to 98.7 percent!

Look at the State box on the bottom right: 2D gives each intermediate state its own row number and column index. That frees the model from wasting effort finding where each state starts, so it can focus on the state information itself.

## Slide 7
Now we lock in this 98.7 percent 2D model and ask three clear questions.

Q1 asks when intermediate steps help and where they fail.

Q2 looks at failed models: do they fail on single steps, or only in continuous multi-step generation?

And Q3 looks at our best-performing models: do they truly read and use their intermediate states?

## Slide 8
Here is Q1, with the experiment setup on top and results below.

On the left, we test 3-step unseen programs R-C-T while supervising only one intermediate state. Putting that state right after R splits the unseen RC pair and reaches 79.1 percent. Putting it after C skips over RC, and accuracy drops to 3.3 percent—worse than "#" Filler! Giving the true state s2 brings it back to 70.3 percent, showing the state must split the unseen pair.

[Click]
On the right, if C is trained only at Step 1, or if test strings exceed length 16 or depth 4, accuracy drops to zero. So steps help only when they split the unseen pair within trained position, width, and depth.

## Slide 9
In Q2, why did those models get zero percent? We test two zero-percent models with frozen weights: Narrow, where C was trained only at Step 1, and Broad tested on 8-step programs.

With a normal continuous prompt, both get zero. Yet on single operations alone, Narrow still gets 99.6 percent! And with a step-by-step reset—feeding each output string back with just the next single operation—accuracy jumps to 97.6 and 99.8 percent!

[Click]
On the right are the two reasons continuous generation fails. First, at Step 1, just seeing the unfamiliar "R C" prompt makes attention get Step 1 wrong. Second, even when Step 1 gets s1 right, in 280 out of 282 errors, Step 2 ignores s1 and copies the initial input s0! So single-step skills are fine; failure comes from multi-step interference.

## Slide 10
Now Q3: do our best models truly use their intermediate states?

In Test A on the left, we keep input s0 locked and change one letter in s1 from c to b, creating "ba". As the animation shows, our 2D State model applies rule C and changes the next letter in the answer 98.3 percent of the time! Hiding s1 at test time drops accuracy to 0.1 percent, and blocking attention to s1 gives only 0.02 percent follow rate.

[Click]
In Test B on the right, we keep old s0 locked and replace the whole state s1 with a new string s1-prime. Local operations T and C follow the new state 98 percent of the time, while global reversal R drops to 41.7 percent, often copying old s0. So yes—best models truly read their states, though global operations still look back at early input.

## Slide 11
To check that this holds beyond strings, we tested 3-register arithmetic modulo 7, holding out unseen multiply-then-add steps across six new seeds.

Everything holds up: State reaches 89.3 percent versus 33.7 for Direct and 25.9 for Filler, step-by-step reset hits 99.7 percent, and changing a used register flips the answer 86.8 percent of the time.

## Slide 12
To sum up: intermediate steps do not work just by adding extra tokens. They help—up to 98.7 percent—only when they split an unseen combination into aligned, well-trained single-step handoffs.

Q1 shows states must split the unseen pair with 2D alignment; Q2 shows zero-percent failures come from multi-step interference while single steps stay at 99.6 percent; and Q3 shows our best models truly read their states.

As a limitation, we use small 0.83M symbolic models with explicit 2D coordinates rather than natural-language LLMs. Looking ahead, we can bring structured state alignment to larger models, and use step-by-step context reset in multi-step LLM agent systems so long histories do not interfere.

## Slide 13
Thank you for listening! Xinfeng and I are happy to take your questions.
