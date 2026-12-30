# Entry Information Form: answers

Text between [brackets] must be completed or deleted. Paragraphs marked **IF DONE** may only be kept once the step has really been done.

## Team Information

- University Name: [to complete]
- Team Name: Vortex
- Instructor: Pr Brahim Ait Skourt
- Students: [3 names]
- Team Leader Tel / Email: [to complete]
- Team Group Photo: [about 2 MB]

## Entry Information

- Topic: Topic 1: Creating Innovative AI Applications Powered by Huawei Cloud
- Entry Name: FireSight
- Applicable Fields: Industry applications (public safety, forest fire response)
- Technologies Used: MindSpore 2.11 (network that forecasts when each road is cut), YOLO11n (smoke and flame detection), Python, Streamlit, Folium. **IF DONE:** Huawei Cloud ECS (hosting), Huawei Cloud OBS (storage).

## 1. Background and value

When a forest fire starts, rescuers must answer three questions quickly: where is the fire, where will it go, and who must leave first? The closest village is not always the most urgent one. A village further away may lose its only usable road earlier, because fire moves faster uphill and with the wind.

FireSight brings these questions together in one web application. A drone sends a photo. A detection model marks smoke and flames, and an operator confirms the fire. The application then simulates how the fire spreads on the real relief and vegetation of the area. A small MindSpore network estimates how many minutes remain before the fire cuts each road. FireSight compares this time with the time needed to evacuate, ranks the inhabited zones, and draws the proposed routes in blue.

The value is in the order of evacuation. On 674 simulated situations, in six places the network had never seen, FireSight chose the right first zone in 87.8% of cases. Choosing the zone closest to the fire was right in 53.0% of cases, and a formula based on relief and wind in 68.5%.

FireSight is meant for civil protection and forest services, for training and for preparing evacuation plans. The 32 areas included cover several continents, with five in Morocco.

FireSight is a decision aid tested in simulation, not a system ready for the field. The drones, their positions, the fire and the roads are simulated. Relief and vegetation are real data. An operator confirms every fire and validates every decision.

## 2. How Huawei Cloud products are used

**What is true today:** the forecasting network is built and trained with MindSpore, Huawei's open-source AI framework. MindSpore is not a Huawei Cloud service, so this section still needs the deployment below.

**Development.** The project is divided into independent parts: detection, simulation engine and web application. Each part has its own files and the simulation and the application have automatic tests. The application calls the engine through a single class, so each part can change without breaking the others. We used an AI coding assistant to write and test parts of the code. [Name the tools really used. Mention CodeArts Agent only if the team used it.]

**Troubleshooting.** The network gives a careful early estimate as well as a middle one. On validation places we compared both and kept the early one for decisions. We also compared the network with simple rules, to check that it was really useful.

**IF DONE: Deployment.** The application runs on an Elastic Cloud Server (Ubuntu 24.04, port 7860). A system service restarts it automatically. The security group opens the application port to everyone and restricts SSH to our own address. We tested it from a phone on a mobile network. [Add captures.]

**IF DONE: Storage.** A private Object Storage Service bucket keeps the photos imported in the application, the demonstration scenarios, the figures and the video. The access keys are kept on the server and never in the public code. [Add captures.]

## Technical Solution

Photo → detection → operator confirms → fire simulation → road forecast → evacuation order → map

### Module 1: Smoke and flame detection

We fine-tuned YOLO11n on 2,000 images from the public D-Fire dataset: 1,400 for training, 300 for tuning and 300 for testing. Near-identical images were removed so that the test stays honest. Training took 20 epochs at 416 pixels, 23.8 minutes on a processor.

```python
from detection.detecteur import detecter
zones = detecter("photo.jpg")   # class, confidence and box of each area
```

### Module 2: Fire and drone simulation

The map has 128 × 128 cells of 50 metres. Fire spreads from cell to cell according to vegetation, slope and wind, with a model adapted from the Alexandridis cellular automaton. Virtual drones share the area around the fire. The forecast uses only what the drones have seen.

### Module 3: Road forecast and evacuation order

A MindSpore network receives 15 values for each road, such as distance, wind and slope. It gives an early, a middle and a late estimate of the time before the road is cut. It was trained on 3,144 simulated fires in 20 places.

```python
margin = minutes_before_the_road_is_cut - minutes_needed_to_evacuate
# the zone with the smallest margin goes first
```

If no road leaves enough time, the application shows an alert and does not draw any proposed route for that zone.

### Results

| Measure | FireSight | Comparison |
|---|---|---|
| Right first zone (674 simulated cases) | 87.8% | 68.5% with a relief and wind formula |
| Chosen road stays open long enough (658 simulated cases) | 99.7% | 80.5% with the shortest road |
| Error on minutes before a road is cut | 20.1 min | 20.5 min with the formula |
| Fire or smoke photos signalled | 169 of 225 | |
| False alarms on photos without fire | 11 of 75 | |
| Detection mAP50 | 0.511 | |

The network is only slightly better than the formula on the minutes. Its real advantage is choosing the first zone. We have not measured any cost reduction.

### Limits

The fire model is not calibrated on real fires. The roads are generated by the program and must be replaced with real roads before any field use. Detection misses 56 of 225 fire or smoke photos.

## Entry Demonstration

- Video: [link or attachment]
- Code: https://github.com/rihab-lam/huawei_ict
- **IF DONE:** Application: http://[IP address]:7860
