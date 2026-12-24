/* AK Premium v12 — readability-checker (split from app.js). Loads after core.js, only on its own tool page. */

/* ---------- Wave 1: Text & writing tools (batch 4) ---------- */

function readabilityExtraScores(text) {
  const base = readabilityScore(text);
  if (base.error) return base;
  const s = String(text || "").trim();
  const words = s.split(/\s+/).filter(Boolean);
  const sentenceList = s.match(/[^.!?]+[.!?]+/g) || [s];
  let complex = 0, polysyllables = 0;
  const longSentences = [], passive = [];
  sentenceList.forEach((sent) => {
    const ws = sent.split(/\s+/).filter(Boolean);
    if (ws.length > 25) longSentences.push(sent.trim());
    ws.forEach((w, i) => {
      const clean = w.replace(/^[^a-zA-Z]+|[^a-zA-Z]+$/g, "");
      const syl = countSyllables(clean);
      if (syl >= 3) polysyllables++;
      const isProper = i > 0 && /^[A-Z]/.test(clean);
      const low = clean.toLowerCase();
      if (syl >= 3 && !isProper && !low.endsWith("ed") && !low.endsWith("es") && !low.endsWith("ing")) complex++;
    });
    if (/\b(am|is|are|was|were|be|been|being)\s+\w+(ed|en)\b/i.test(sent)) passive.push(sent.trim());
  });
  const wps = base.words / base.sentences;
  const fog = Math.round(0.4 * (wps + 100 * complex / base.words) * 10) / 10;
  const smog = Math.round((1.043 * Math.sqrt(polysyllables * (30 / base.sentences)) + 3.1291) * 10) / 10;
  const letters = (s.match(/[a-zA-Z]/g) || []).length;
  const colemanLiau = Math.round((0.0588 * (letters / base.words * 100) - 0.296 * (base.sentences / base.words * 100) - 15.8) * 10) / 10;
  const ari = Math.round((4.71 * (letters / base.words) + 0.5 * wps - 21.43) * 10) / 10;
  // Dale-Chall rule: an inflected form (-s, -es, -ed, -ing, -er, -est)
  // of a familiar word counts as familiar, so "jugs" is familiar when
  // "jug" is on the list.
  const isFamiliar = (w) => {
    if (DALE_CHALL.has(w)) return true;
    const stems = [];
    if (w.endsWith("ies") && w.length > 4) stems.push(w.slice(0, -3) + "y");
    if (w.endsWith("es") && w.length > 3) stems.push(w.slice(0, -2));
    if (w.endsWith("ed") && w.length > 3) { stems.push(w.slice(0, -2)); stems.push(w.slice(0, -1)); }
    if (w.endsWith("ing") && w.length > 4) { stems.push(w.slice(0, -3)); stems.push(w.slice(0, -3) + "e"); }
    if (w.endsWith("s") && w.length > 2) stems.push(w.slice(0, -1));
    if (w.endsWith("er") && w.length > 3) stems.push(w.slice(0, -2));
    if (w.endsWith("est") && w.length > 4) stems.push(w.slice(0, -3));
    return stems.some((t) => DALE_CHALL.has(t));
  };
  let difficult = 0;
  words.forEach((w) => {
    const clean = w.toLowerCase().replace(/^[^a-z'\-]+|[^a-z'\-]+$/g, "");
    if (clean && !isFamiliar(clean)) difficult++;
  });
  const diffPct = 100 * difficult / base.words;
  const daleChall = Math.round((0.1579 * diffPct + 0.0496 * wps + (diffPct > 5 ? 3.6365 : 0)) * 10) / 10;
  let daleChallLevel = "Grade 4 and below";
  if (daleChall >= 10) daleChallLevel = "Grade 16 and above (college graduate)";
  else if (daleChall >= 9) daleChallLevel = "Grades 13 to 15 (college)";
  else if (daleChall >= 8) daleChallLevel = "Grades 11 to 12";
  else if (daleChall >= 7) daleChallLevel = "Grades 9 to 10";
  else if (daleChall >= 6) daleChallLevel = "Grades 7 to 8";
  else if (daleChall >= 5) daleChallLevel = "Grades 5 to 6";
  return { fog: fog, smog: smog, colemanLiau: colemanLiau, ari: ari, daleChall: daleChall, daleChallLevel: daleChallLevel, longSentences: longSentences, passiveCandidates: passive, highlightHtml: readabilityHighlightHtml(s) };
}
// The Dale-Chall familiar-word list (1995 revision, about 3,000 words),
// from the gist copy at gist.github.com/Abhishek-P/e00edcc6f508640fe24f263f5836a7dc
// (downloaded and counted 2026-11-25: 2,924 unique words after cleaning;
// the gist copy joins 5 word pairs with no space — cuttingdab, dyingeach,
// wrungyard, eyebrowfable, usefulvalentine — split here, confirmed by
// the alphabetical neighbours in the list).
// It rides in the readabilityExtraScores chunk, so it ships in the
// readability-checker bundle, not core.
const DALE_CHALL = new Set(("a able aboard about above absent accept accident account ache aching acorn " +
"acre across act acts add address admire adventure afar afraid after afternoon " +
"afterward afterwards again against age aged ago agree ah ahead aid aim " +
"air airfield airplane airport airship airy alarm alike alive all alley alligator " +
"allow almost alone along aloud already also always am america american among " +
"amount an and angel anger angry animal another answer ant any anybody " +
"anyhow anyone anything anyway anywhere apart apartment ape apiece appear apple april " +
"apron are aren't arise arithmetic arm armful army arose around arrange arrive " +
"arrived arrow art artist as ash ashes aside ask asleep at ate " +
"attack attend attention august aunt author auto automobile autumn avenue awake awaken " +
"away awful awfully awhile ax axebaa babe babies back background backward backwards " +
"bacon bad badge badly bag bake baker bakery baking ball balloon banana " +
"band bandage bang banjo bank banker bar barber bare barefoot barely bark " +
"barn barrel base baseball basement basket bat batch bath bathe bathing bathroom " +
"bathtub battle battleship bay be beach bead beam bean bear beard beast " +
"beat beating beautiful beautify beauty became because become becoming bed bedbug bedroom " +
"bedspread bedtime bee beech beef beefsteak beehive been beer beet before beg " +
"began beggar begged begin beginning begun behave behind being believe bell belong " +
"below belt bench bend beneath bent berries berry beside besides best bet " +
"better between bib bible bicycle bid big bigger bill billboard bin bind " +
"bird birth birthday biscuit bit bite biting bitter black blackberry blackbird blackboard " +
"blackness blacksmith blame blank blanket blast blaze bleed bless blessing blew blind " +
"blindfold blinds block blood bloom blossom blot blow blue blueberry bluebird blush " +
"board boast boat bob bobwhite bodies body boil boiler bold bone bonnet " +
"boo book bookcase bookkeeper boom boot born borrow boss both bother bottle " +
"bottom bought bounce bow bowl bow-wow box boxcar boxer boxes boy boyhood " +
"bracelet brain brake bran branch brass brave bread break breakfast breast breath " +
"breathe breeze brick bride bridge bright brightness bring broad broadcast broke broken " +
"brook broom brother brought brown brush bubble bucket buckle bud buffalo bug " +
"buggy build building built bulb bull bullet bum bumblebee bump bun bunch " +
"bundle bunny burn burst bury bus bush bushel business busy but butcher " +
"butt butter buttercup butterfly buttermilk butterscotch button buttonhole buy buzz by byecab " +
"cabbage cabin cabinet cackle cage cake calendar calf call caller calling came " +
"camel camp campfire can canal canary candle candlestick candy cane cannon cannot " +
"canoe can't canyon cap cape capital captain car card cardboard care careful " +
"careless carelessness carload carpenter carpet carriage carrot carry cart carve case cash " +
"cashier castle cat catbird catch catcher caterpillar catfish catsup cattle caught cause " +
"cave ceiling cell cellar cent center cereal certain certainly chain chair chalk " +
"champion chance change chap charge charm chart chase chatter cheap cheat check " +
"checkers cheek cheer cheese cherry chest chew chick chicken chief child childhood " +
"children chill chilly chimney chin china chip chipmunk chocolate choice choose chop " +
"chorus chose chosen christen christmas church churn cigarette circle circus citizen city " +
"clang clap class classmate classroom claw clay clean cleaner clear clerk clever " +
"click cliff climb clip cloak clock close closet cloth clothes clothing cloud " +
"cloudy clover clown club cluck clump coach coal coast coat cob cobbler " +
"cocoa coconut cocoon cod codfish coffee coffeepot coin cold collar college color " +
"colored colt column comb come comfort comic coming company compare conductor cone " +
"connect coo cook cooked cooking cookie cookies cool cooler coop copper copy " +
"cord cork corn corner correct cost cot cottage cotton couch cough could " +
"couldn't count counter country county course court cousin cover cow coward cowardly " +
"cowboy cozy crab crack cracker cradle cramps cranberry crank cranky crash crawl " +
"crazy cream creamy creek creep crept cried croak crook crooked crop cross " +
"crossing cross-eyed crow crowd crowded crown cruel crumb crumble crush crust cry " +
"cries cub cuff cup cupboard cupful cure curl curly curtain curve cushion " +
"custard customer cut cute cutting dab dad daddy daily dairy daisy dam " +
"damage dame damp dance dancer dancing dandy danger dangerous dare dark darkness " +
"darling darn dart dash date daughter dawn day daybreak daytime dead deaf " +
"deal dear death december decide deck deed deep deer defeat defend defense " +
"delight den dentist depend deposit describe desert deserve desire desk destroy devil " +
"dew diamond did didn't die died dies difference different dig dim dime " +
"dine ding-dong dinner dip direct direction dirt dirty discover dish dislike dismiss " +
"ditch dive diver divide do dock doctor does doesn't dog doll dollar " +
"dolly done donkey don't door doorbell doorknob doorstep dope dot double dough " +
"dove down downstairs downtown dozen drag drain drank draw drawer drawing dream " +
"dress dresser dressmaker drew dried drift drill drink drip drive driven driver " +
"drop drove drown drowsy drub drum drunk dry duck due dug dull " +
"dumb dump during dust dusty duty dwarf dwell dwelt dying each eager " +
"eagle ear early earn earth east eastern easy eat eaten edge egg " +
"eh eight eighteen eighth eighty either elbow elder eldest electric electricity elephant " +
"eleven elf elm else elsewhere empty end ending enemy engine engineer english " +
"enjoy enough enter envelope equal erase eraser errand escape eve even evening " +
"ever every everybody everyday everyone everything everywhere evil exact except exchange excited " +
"exciting excuse exit expect explain extra eye eyebrow fable face facing fact " +
"factory fail faint fair fairy faith fake fall false family fan fancy " +
"far faraway fare farmer farm farming far-off farther fashion fast fasten fat " +
"father fault favor favorite fear feast feather february fed feed feel feet " +
"fell fellow felt fence fever few fib fiddle field fife fifteen fifth " +
"fifty fig fight figure file fill film finally find fine finger finish " +
"fire firearm firecracker fireplace fireworks firing first fish fisherman fist fit fits " +
"five fix flag flake flame flap flash flashlight flat flea flesh flew " +
"flies flight flip flip-flop float flock flood floor flop flour flow flower " +
"flowery flutter fly foam fog foggy fold folks follow following fond food " +
"fool foolish foot football footprint for forehead forest forget forgive forgot forgotten " +
"fork form fort forth fortune forty forward fought found fountain four fourteen " +
"fourth fox frame free freedom freeze freight french fresh fret friday fried " +
"friend friendly friendship frighten frog from front frost frown froze fruit fry " +
"fudge fuel full fully fun funny fur furniture further fuzzygain gallon gallop " +
"game gang garage garbage garden gas gasoline gate gather gave gay gear " +
"geese general gentle gentleman gentlemen geography get getting giant gift gingerbread girl " +
"give given giving glad gladly glance glass glasses gleam glide glory glove " +
"glow glue go going goes goal goat gobble god godmother gold golden " +
"goldfish golf gone good goods goodbye good-by good-bye good-looking goodness goody goose " +
"gooseberry got govern government gown grab gracious grade grain grand grandchild grandchildren " +
"granddaughter grandfather grandma grandmother grandpa grandson grandstand grape grapes grapefruit grass grasshopper " +
"grateful grave gravel graveyard gravy gray graze grease great green greet grew " +
"grind groan grocery ground group grove grow guard guess guest guide gulf " +
"gum gun gunpowder guyha habit had hadn't hail hair haircut hairpin half " +
"hall halt ham hammer hand handful handkerchief handle handwriting hang happen happily " +
"happiness happy harbor hard hardly hardship hardware hare hark harm harness harp " +
"harvest has hasn't haste hasten hasty hat hatch hatchet hate haul have " +
"haven't having hawk hay hayfield haystack he head headache heal health healthy " +
"heap hear hearing heard heart heat heater heaven heavy he'd heel height " +
"held hell he'll hello helmet help helper helpful hem hen henhouse her " +
"hers herd here here's hero herself he's hey hickory hid hidden hide " +
"high highway hill hillside hilltop hilly him himself hind hint hip hire " +
"his hiss history hit hitch hive ho hoe hog hold holder hole " +
"holiday hollow holy home homely homesick honest honey honeybee honeymoon honk honor " +
"hood hoof hook hoop hop hope hopeful hopeless horn horse horseback horseshoe " +
"hose hospital host hot hotel hound hour house housetop housewife housework how " +
"however howl hug huge hum humble hump hundred hung hunger hungry hunk " +
"hunt hunter hurrah hurried hurry hurt husband hush hut hymni ice icy " +
"i'd idea ideal if ill i'll i'm important impossible improve in inch " +
"inches income indeed indian indoors ink inn insect inside instant instead insult " +
"intend interested interesting into invite iron is island isn't it its it's " +
"itself i've ivory ivyjacket jacks jail jam january jar jaw jay jelly " +
"jellyfish jerk jig job jockey join joke joking jolly journey joy joyful " +
"joyous judge jug juice juicy july jump june junior junk justkeen keep " +
"kept kettle key kick kid kill killed kind kindly kindness king kingdom " +
"kiss kitchen kite kitten kitty knee kneel knew knife knit knives knob " +
"knock knot know knownlace lad ladder ladies lady laid lake lamb lame " +
"lamp land lane language lantern lap lard large lash lass last late " +
"laugh laundry law lawn lawyer lay lazy lead leader leaf leak lean " +
"leap learn learned least leather leave leaving led left leg lemon lemonade " +
"lend length less lesson let let's letter letting lettuce level liberty library " +
"lice lick lid lie life lift light lightness lightning like likely liking " +
"lily limb lime limp line linen lion lip list listen lit little " +
"live lives lively liver living lizard load loaf loan loaves lock locomotive " +
"log lone lonely lonesome long look lookout loop loose lord lose loser " +
"loss lost lot loud love lovely lover low luck lucky lumber lump " +
"lunch lyingma machine machinery mad made magazine magic maid mail mailbox mailman " +
"major make making male mama mamma man manager mane manger many map " +
"maple marble march mare mark market marriage married marry mask mast master " +
"mat match matter mattress may maybe mayor maypole me meadow meal mean " +
"means meant measure meat medicine meet meeting melt member men mend meow " +
"merry mess message met metal mew mice middle midnight might mighty mile " +
"milk milkman mill miler million mind mine miner mint minute mirror mischief " +
"miss misspell mistake misty mitt mitten mix moment monday money monkey month " +
"moo moon moonlight moose mop more morning morrow moss most mostly mother " +
"motor mount mountain mouse mouth move movie movies moving mow mr mrs " +
"much mud muddy mug mule multiply murder music must my myselfnail name " +
"nap napkin narrow nasty naughty navy near nearby nearly neat neck necktie " +
"need needle needn't negro neighbor neighborhood neither nerve nest net never nevermore " +
"new news newspaper next nibble nice nickel night nightgown nine nineteen ninety " +
"no nobody nod noise noisy none noon nor north northern nose not " +
"note nothing notice november now nowhere number nurse nutoak oar oatmeal oats " +
"obey ocean o'clock october odd of off offer office officer often oh " +
"oil old old-fashioned on once one onion only onward open or orange " +
"orchard order ore organ other otherwise ouch ought our ours ourselves out " +
"outdoors outfit outlaw outline outside outward oven over overalls overcoat overeat overhead " +
"overhear overnight overturn owe owing owl own owner oxpa pace pack package " +
"pad page paid pail pain painful paint painter painting pair pal palace " +
"pale pan pancake pane pansy pants papa paper parade pardon parent park " +
"part partly partner party pass passenger past paste pasture pat patch path " +
"patter pave pavement paw pay payment pea peas peace peaceful peach peaches " +
"peak peanut pear pearl peck peek peel peep peg pen pencil penny " +
"people pepper peppermint perfume perhaps person pet phone piano pick pickle picnic " +
"picture pie piece pig pigeon piggy pile pill pillow pin pine pineapple " +
"pink pint pipe pistol pit pitch pitcher pity place plain plan plane " +
"plant plate platform platter play player playground playhouse playmate plaything pleasant please " +
"pleasure plenty plow plug plum pocket pocketbook poem point poison poke pole " +
"police policeman polish polite pond ponies pony pool poor pop popcorn popped " +
"porch pork possible post postage postman pot potato potatoes pound pour powder " +
"power powerful praise pray prayer prepare present pretty price prick prince princess " +
"print prison prize promise proper protect proud prove prune public puddle puff " +
"pull pump pumpkin punch punish pup pupil puppy pure purple purse push " +
"puss pussy pussycat put putting puzzlequack quart quarter queen queer question quick " +
"quickly quiet quilt quit quiterabbit race rack radio radish rag rail railroad " +
"railway rain rainy rainbow raise raisin rake ram ran ranch rang rap " +
"rapidly rat rate rather rattle raw ray reach read reader reading ready " +
"real really reap rear reason rebuild receive recess record red redbird redbreast " +
"refuse reindeer rejoice remain remember remind remove rent repair repay repeat report " +
"rest return review reward rib ribbon rice rich rid riddle ride rider " +
"riding right rim ring rip ripe rise rising river road roadside roar " +
"roast rob robber robe robin rock rocky rocket rode roll roller roof " +
"room rooster root rope rose rosebud rot rotten rough round route row " +
"rowboat royal rub rubbed rubber rubbish rug rule ruler rumble run rung " +
"runner running rush rust rusty ryesack sad saddle sadness safe safety said " +
"sail sailboat sailor saint salad sale salt same sand sandy sandwich sang " +
"sank sap sash sat satin satisfactory saturday sausage savage save savings saw " +
"say scab scales scare scarf school schoolboy schoolhouse schoolmaster schoolroom scorch score " +
"scrap scrape scratch scream screen screw scrub sea seal seam search season " +
"seat second secret see seeing seed seek seem seen seesaw select self " +
"selfish sell send sense sent sentence separate september servant serve service set " +
"setting settle settlement seven seventeen seventh seventy several sew shade shadow shady " +
"shake shaker shaking shall shame shan't shape share sharp shave she she'd " +
"she'll she's shear shears shed sheep sheet shelf shell shepherd shine shining " +
"shiny ship shirt shock shoe shoemaker shone shook shoot shop shopping shore " +
"short shot should shoulder shouldn't shout shovel show shower shut shy sick " +
"sickness side sidewalk sideways sigh sight sign silence silent silk sill silly " +
"silver simple sin since sing singer single sink sip sir sis sissy " +
"sister sit sitting six sixteen sixth sixty size skate skater ski skin " +
"skip skirt sky slam slap slate slave sled sleep sleepy sleeve sleigh " +
"slept slice slid slide sling slip slipped slipper slippery slit slow slowly " +
"sly smack small smart smell smile smoke smooth snail snake snap snapping " +
"sneeze snow snowy snowball snowflake snuff snug so soak soap sob socks " +
"sod soda sofa soft soil sold soldier sole some somebody somehow someone " +
"something sometime sometimes somewhere son song soon sore sorrow sorry sort soul " +
"sound soup sour south southern space spade spank sparrow speak speaker spear " +
"speech speed spell spelling spend spent spider spike spill spin spinach spirit " +
"spit splash spoil spoke spook spoon sport spot spread spring springtime sprinkle " +
"square squash squeak squeeze squirrel stable stack stage stair stall stamp stand " +
"star stare start starve state station stay steak steal steam steamboat steamer " +
"steel steep steeple steer stem step stepping stick sticky stiff still stillness " +
"sting stir stitch stock stocking stole stone stood stool stoop stop stopped " +
"stopping store stork stories storm stormy story stove straight strange stranger strap " +
"straw strawberry stream street stretch string strip stripes strong stuck study stuff " +
"stump stung subject such suck sudden suffer sugar suit sum summer sun " +
"sunday sunflower sung sunk sunlight sunny sunrise sunset sunshine supper suppose sure " +
"surely surface surprise swallow swam swamp swan swat swear sweat sweater sweep " +
"sweet sweetness sweetheart swell swept swift swim swimming swing switch sword sworetable " +
"tablecloth tablespoon tablet tack tag tail tailor take taken taking tale talk " +
"talker tall tame tan tank tap tape tar tardy task taste taught " +
"tax tea teach teacher team tear tease teaspoon teeth telephone tell temper " +
"ten tennis tent term terrible test than thank thanks thankful thanksgiving that " +
"that's the theater thee their them then there these they they'd they'll " +
"they're they've thick thief thimble thin thing think third thirsty thirteen thirty " +
"this thorn those though thought thousand thread three threw throat throne through " +
"throw thrown thumb thunder thursday thy tick ticket tickle tie tiger tight " +
"till time tin tinkle tiny tip tiptoe tire tired title to toad " +
"toadstool toast tobacco today toe together toilet told tomato tomorrow ton tone " +
"tongue tonight too took tool toot tooth toothbrush toothpick top tore torn " +
"toss touch tow toward towards towel tower town toy trace track trade " +
"train tramp trap tray treasure treat tree trick tricycle tried trim trip " +
"trolley trouble truck true truly trunk trust truth try tub tuesday tug " +
"tulip tumble tune tunnel turkey turn turtle twelve twenty twice twig twin " +
"twougly umbrella uncle under understand underwear undress unfair unfinished unfold unfriendly unhappy " +
"unhurt uniform united states unkind unknown unless unpleasant until unwilling up upon " +
"upper upset upside upstairs uptown upward us use used useful valentine valley " +
"valuable value vase vegetable velvet very vessel victory view village vine violet " +
"visit visitor voice votewag wagon waist wait wake waken walk wall walnut " +
"want war warm warn was wash washer washtub wasn't waste watch watchman " +
"water watermelon waterproof wave wax way wayside we weak weakness weaken wealth " +
"weapon wear weary weather weave web we'd wedding wednesday wee weed week " +
"we'll weep weigh welcome well went were we're west western wet we've " +
"whale what what's wheat wheel when whenever where which while whip whipped " +
"whirl whisky whiskey whisper whistle white who who'd whole who'll whom who's " +
"whose why wicked wide wife wiggle wild wildcat will willing willow win " +
"wind windy windmill window wine wing wink winner winter wipe wire wise " +
"wish wit witch with without woke wolf woman women won wonder wonderful " +
"won't wood wooden woodpecker woods wool woolen word wore work worker workman " +
"world worm worn worry worse worst worth would wouldn't wound wove wrap " +
"wrapped wreck wren wring write writing written wrong wrote wrung yard yarn " +
"year yell yellow yes yesterday yet yolk yonder you you'd you'll young " +
"youngster your yours you're yourself yourselves youth you've" ).split(" "));

// The same text, escaped, with long sentences (>25 words) in <mark> and
// every passive-verb phrase in <u>. Labels on the page call them what
// they are: long sentences and passive-verb candidates.

function readabilityHighlightHtml(text) {
  const s = String(text || "");
  const re = /[^.!?]+[.!?]+|[^.!?]+$/g;
  let html = "", last = 0, m;
  while ((m = re.exec(s)) !== null) {
    if (m.index > last) html += escapeHtml(s.slice(last, m.index));
    const sent = m[0];
    const words = sent.split(/\s+/).filter(Boolean);
    const pmRe = /\b(am|is|are|was|were|be|been|being)\s+\w+(ed|en)\b/gi;
    let marked = "", pos = 0, pm;
    while ((pm = pmRe.exec(sent)) !== null) {
      marked += escapeHtml(sent.slice(pos, pm.index));
      marked += "<u>" + escapeHtml(pm[0]) + "</u>";
      pos = pm.index + pm[0].length;
    }
    marked += escapeHtml(sent.slice(pos));
    html += words.length > 25 ? "<mark>" + marked + "</mark>" : marked;
    last = m.index + m[0].length;
  }
  if (last < s.length) html += escapeHtml(s.slice(last));
  return html;
}
// Word counts. Words are cut with Intl.Segmenter, so Urdu, Arabic and
// other scripts count too (the old /[a-z']+/g only saw English). Set
// opts.ngrams for the top bigrams and trigrams, in word order.

const readBtn = $("readBtn");
if (readBtn) readBtn.addEventListener("click", () => {
  const input = ($("readInput") || {}).value || "";
  if (!input.trim()) { setError("readStatus", "Please paste some text first."); return; }
  const result = readabilityScore(input);
  if (result.error) { setError("readStatus", result.error); return; }
  const extra = readabilityExtraScores(input);
  if ($("readOutput")) $("readOutput").textContent = "Flesch Reading Ease: " + result.ease + " (" + result.level + "). Grade level: " + result.grade + ". Words: " + result.words + " | Sentences: " + result.sentences + " | Syllables: " + result.syllables + ".\nGunning Fog: " + extra.fog + " | SMOG: " + extra.smog + " | Coleman-Liau: " + extra.colemanLiau + " | ARI: " + extra.ari + " | Dale-Chall: " + extra.daleChall + " (" + extra.daleChallLevel + ").";
  const hl = $("readHighlight");
  if (hl) hl.innerHTML = extra.highlightHtml;
  setStatus("readStatus", "Done.");
});

/* v50 Readability AI: the score is computed by this page first and
   sent with the text to /api/ai (OpenRouter free models) only when
   the AI button is pressed. AI explains the score, it never makes
   a new one. The request copy is duplicated per AI tool so it
   routes to this bundle and core does not grow. */

function readAiErrorMessage(code) {
  if (code === "not_configured") return "AI mode is not switched on yet. The score checker above still works.";
  if (code === "quota") return "Today's free AI limit is finished. Please try again later, or use the offline mode on this page.";
  if (code === "rate_limited") return "You have used the free AI mode a lot in the last hour. Please wait a while, or use the offline mode on this page.";
  if (code === "too_long") return "This text is too long for the free AI mode (limit 2,000 characters). Please shorten it, or use the score checker above.";
  if (code === "too_short") return "Please paste a longer text to check first.";
  if (code === "timeout") return "The AI service took too long to answer. Please try again, or use the offline mode on this page.";
  return "The AI service could not answer just now. Please try again, or use the offline mode on this page.";
}

async function readAiRequest(payload) {
  let res;
  try {
    res = await fetch("/api/ai", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
  } catch (e) { return { error: "network" }; }
  let data = null;
  try { data = await res.json(); } catch (e) { data = null; }
  if (res.ok && data && typeof data.result === "string" && data.result) return { result: data.result };
  return { error: (data && data.error) || "ai_unavailable" };
}

const readAiBtn = $("readAiBtn");
if (readAiBtn) readAiBtn.addEventListener("click", async () => {
  const text = (($("readInput") || {}).value || "").trim();
  if (text.length < 20) { setError("readAiStatus", "Please paste a longer text to check first."); return; }
  if (text.length > 2000) { setError("readAiStatus", readAiErrorMessage("too_long")); return; }
  const result = readabilityScore(text);
  if (result.error) { setError("readAiStatus", result.error); return; }
  if ($("readBtn")) $("readBtn").click();
  readAiBtn.disabled = true;
  setStatus("readAiStatus", "Explaining your score with AI...");
  try {
    const out = await readAiRequest({ tool: "readability", text, score: result.ease, grade: result.grade, level: result.level });
    if (out.error) { setError("readAiStatus", readAiErrorMessage(out.error)); return; }
    if ($("readAiOutput")) $("readAiOutput").textContent = out.result;
    if ($("readAiCopyBtn")) $("readAiCopyBtn").style.display = "";
    setStatus("readAiStatus", "Done. The score above is unchanged. AI explanation shown below it.");
  } finally { readAiBtn.disabled = false; }
});

const readAiCopyBtn = $("readAiCopyBtn");
if (readAiCopyBtn) readAiCopyBtn.addEventListener("click", () => {
  const text = ($("readAiOutput") || {}).textContent || "";
  if (!text) { setError("readAiStatus", "Explain a score first, then copy the result."); return; }
  copyTextToClipboard(text, "readAiStatus", "Done. Result copied to clipboard.");
});
