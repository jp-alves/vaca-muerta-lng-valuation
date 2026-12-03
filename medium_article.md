# Can Vaca Muerta gas survive an LNG glut?

*I valued Argentina's US$51 billion LNG project with public well data, a cash flow model and 10,000 simulated futures.*

On 30 November 2026, YPF, Eni and XRG approved Argentina LNG. The plan is to pipe shale gas more than 500 km from Vaca Muerta to the Atlantic, liquefy it on two floating units and export 12 million tonnes a year. The bill is about US$51 billion over the life of the project.

The timing made me curious. Gas is expensive today: European gas averaged about US$28 per million British thermal units (MMBtu) in November. But the first cargo is due in 2030, and Wood Mackenzie, as quoted in the Argentine press, sees European gas settling near US$8 between 2030 and 2035.

My background is in energy and geosciences, and I am moving into quantitative development. This project had both, so I built a model. The code is on GitHub [add link].

## The US$9 billion puzzle

The project expects exports of US$9 billion a year from 2033. I checked that number with one multiplication.

Twelve million tonnes of LNG hold about 624 million MMBtu. At US$8 at the port, that is US$5 billion a year. To reach US$9 billion with LNG alone, the port price would have to be US$14.4.

Part of the gap can come from liquids. Some shale gas comes up with condensate, propane and butane, which sell at prices closer to oil. So I went to the well data to see how wet this gas is.

![Liquids yield by block](images/liquids_yield.png)

The project's blocks have produced between 39 and 101 barrels of liquids per million cubic feet of gas. Fortín de Piedra, a large gas block in the same formation, gives 12. That supports the idea, with a warning: it rests on seven wells with 18 months of history at most, and liquids yield usually falls with time. I used 40 barrels and a wide range.

## From wells to cash

Argentina publishes monthly production for every unconventional well. I kept 562 horizontal gas wells in Vaca Muerta and fitted an Arps decline curve to the 463 with at least two years of data.

A decline curve can always look good on the data it was fitted to. So I fitted each older well on its first 24 months and predicted the next 24. For the rate on days the wells were flowing, the median prediction was 4% too low. Individual wells were often far off, with most between 0.56 and 1.30 times the real volume. Wells also get shut in, so I assume they flow 90% of the time. That accuracy is acceptable for an average of hundreds of wells and poor for any single one.

The average well from two comparable blocks then feeds a drilling schedule. Each year the model drills what it needs to keep the floating units full, up to the 1,416 wells reported. Costs per well and for infrastructure are set from the reported totals. In the base case the model needs 1,169 wells and US$45.7 billion of capex, below the 1,416 wells and US$50.7 billion reported, which flatters my result. Operating costs and shipping are not public, so I set ranges and labelled them as assumptions.

## The answer before risk

With LNG at US$8 delivered, oil at US$70 and a 10% real discount rate, the project loses US$2.6 billion of value. Its return is 8.3%. Someone with an 8% hurdle would approve it, and someone with 10% would not.

The breakeven is US$7.7 at the port, or US$8.9 delivered. That is above the price forecast for the 2030s.

The model also earns less than the sponsors report: US$6.4 billion in 2033, against US$9 billion. I left that gap alone. They know their contracts and their liquids volumes, and I don't.

## The answer with risk

A single number hides the question I started with, so I ran 10,000 scenarios in which prices, costs, well quality, liquids and the start date all vary together.

I made one choice I did not expect to matter so much. LNG prices revert slowly to their average, with an estimated half-life of 3.8 years. If the simulation starts from today's crisis price, LNG still averages US$13.5 in 2030, even when the long-run price is US$8. That is no glut. So I ran both versions: one starts from today's price, and the other starts with prices already at the long-run level.

![NPV distribution](images/npv_distribution.png)

With a long-run price of US$8, the project loses value in 78% of the glut scenarios and 62% of the ones that start from today's price. At US$12 those figures drop to 41% and 31%. Different but defensible choices, about delays and which wells I compare with, move the 78% between 74% and 83%.

The average result is also worse than the base case. Good wells help less than bad wells hurt, because once the floating units are full, better wells only save drilling money, while weak wells hit the 1,416-well cap and leave ships short of gas. The cap binds in 41% of scenarios, and I treat it as fixed, although the sponsors could ask to drill more. Cost overruns and delays are more likely than their opposites in my ranges.

## What if the wars end?

Two conflicts sit behind today's price: Russia's war in Ukraine and the 2026 Gulf conflict. I wanted to know what the project would earn once prices settle, so I let them fall from November's level to three versions of normal.

![Price paths back to normal](images/price_normalisation.png)

If prices return by 2030 to where they were in the year before the Gulf conflict (about US$11.6 for LNG), the base case is worth US$7.4 billion and returns 14.2%. At the average of 2015 to 2019, raised 30% for inflation, it is worth US$4.1 billion and returns 12.4%. At the US$8 glut price it loses US$2.6 billion.

The date matters less than I expected. The project sells nothing before 2030, so a price that normalises in 2028 gives the same result as one that normalises in 2030. Three extra years of high prices, to 2033, add about US$1.5 billion.

Peace alone would not sink this project. A supply wave that pushes prices below their pre-war level would. Even in the 2025 case, 45% of my scenarios lose value, because wells, costs and delays stay uncertain.

The war is not the whole story of these prices either. European gas had already reached US$38 in December 2021, two months before the invasion.

## What moves the result

![Tornado chart](images/tornado.png)

The LNG price comes first, which was expected. The condensate yield comes second, which a purely financial model would have missed. If the wells give 60 barrels per million cubic feet, the pooled average of the project wells so far, the base case turns positive.

## What the tax regime is worth

Argentina LNG was admitted to RIGI, a regime for large investments with a 25% income tax, fast depreciation and no export duties. In my base case it is worth about US$4.5 billion. Without it, the breakeven at the port rises from US$7.7 to US$9.9.

I could not confirm the export duty the project would pay outside RIGI, so I assumed 8%. With no duty, RIGI is worth about US$2.5 billion.

If RIGI were revoked in 2035, the project would lose about US$2.2 billion of value. The regime promises 30 years of stability, and that promise is part of what investors are buying.

## What I would not trust

- The exact NPV. Breakevens and sensitivities are sturdier.
- My operating costs, shipping and natural gas liquids. They are judgement.
- The long tail of the decline curves. The backtest covers two years, and the project runs for twenty.
- The comparison with other gas fields. Most of my comparison wells are in Fortín de Piedra, which is drier than the project blocks. With La Calera alone, which is closer in liquids, the base case loses US$4.9 billion.

I also left out financing, dividend tax, import duties and abandonment costs.

## What I learned

One bug is worth sharing. Some block names in the official data have trailing spaces, so my filter for "FORTIN DE PIEDRA" matched nothing. The code ran and gave a plausible type curve from the other block alone. The well count gave it away. Now the function raises an error when a block is missing.

The sponsors are considering an expansion to 18 million tonnes. That is an option: they can wait and see the price. Valuing it with Longstaff-Schwartz is my next step.

*This is an educational project and not investment advice. Well data: Secretaría de Energía, Argentina. Prices: World Bank.*
