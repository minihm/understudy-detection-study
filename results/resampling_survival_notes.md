# Resampling survival: interpretation constraints

archetype-keyed cache: the L1 decision cache is keyed by archetype_id and L2/L3 prompts use only the archetype-level persona, so jitter reseeding perturbs only L0 rule decisions, think-time and input dynamics; a jitter-reseed survival result tests persona-construction sensitivity on those paths only, and must never be presented as perturbing the full decision path.

rs_mix keeps run seed 42, so 12 of its 19 personas (first_time_novice and low_tech_literacy_user) are the same individuals with the same session seeds as module 7's activation-default arms (dry read 10 #15).

entry_removal_saved_partial ran no resampling arms (amendment 2): it cannot be a hit by construction (recorded verdict near_miss_wrong_type).

server_error_saved_route was a module 7 miss and is not in the survival denominator; it scored a hit in rs_mix.
