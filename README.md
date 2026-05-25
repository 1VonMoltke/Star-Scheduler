# Star Scheduler: A Multi-Agent Resource Orchestrator

Star Scheduler is a multi-agent resource orchestrator. The framework it is based on is a home or server room environment with multiple old devices. By using a central device as a server, it is responsible for collecting, scheduling, and dispatching tasks such as compiling large projects and performing large model inference.

Star Scheduler是一个multi-agent resource orchestrator。其基于的框架是一个拥有多台旧设备的家庭、机房环境。通过使用一个中心设备作为server，负责收集、调度并派发包括大型项目编译、大模型推理等任务。

![StarCraft](./assets/StarCraft.jpg "StarCraft Farmers")

### The key features of Star Scheduler are:

* Utilizes WebSocket for communication between different machines, with a custom protocol defining 6 types of messages
* Simulates real devices based on randomly generated device data, combined with thermodynamic models and CPU load curves
* Employs a star topology connection consisting of a central Master Agent and multiple Worker Agents, where the Master Agent uniformly receives, distributes, and regulates tasks
* Features a reinforcement learning scheduling algorithm inspired by the worker-collecting mechanism of StarCraft, using a Token function for dynamically generated rewards

### Star Scheduler的关键特征有:

- 采用WebSocket进行不同机器间的通信，自定义6种信息类型的协议
- 基于随机生成的设备数据，以及热力学模型、CPU负载曲线的现实设备模拟
- 以中心Master Agent和多个Worker Agents构成的星形拓扑连接方式，由Master Agent统一接收、分发、调控任务的框架。
- 基于星际争霸农民采矿机制，采用Token函数的动态生成奖励的强化学习调度算法

### 架构设计

Star Scheduler采用的是以Master Agent为中心、调控Worker Agents的星形架构。

##### Master Agent

- Server 模块负责与用户以及各个Workers的通信，当前用户提交任务由Master自己随机生成
- Scheduler 模块负责任务的调度
- Token_manager 模块为Token奖惩的核心引擎
- Monitor 模块负责集群状态的聚合、展示

##### Worker Agent

- Client 模块负责与Master通信
- Executer 模块模拟执行任务
- Sensor 模块生成模拟的温度、CPU占用数据

##### Models

- Messages 定义WebSocket的消息协议，包括6种信息：Register设备注册、Heartbeat当前存活信息简要状态通信、Status Report详细信息通信、Task Assign任务分配、Task Result任务完成情况汇报、Token Update奖惩Token通知
- Device Profile 设备能力，包括CPU核数、散热能力、速度
- Task 任务类型，包括大型编译、模型推理、大规模计算、I/O频繁任务

##### Simulation

- Device Simulator 设备物理行为模拟
- Thermal Model 热力学模型，进行温度模拟
- Load Generator 负载曲线生成

##### CLI

- Dashboard 仪表盘生成

![frame](./assets/frame.png "Frame")

### 调度算法

定义当前状态为各个Workers的状态的聚合

$$
S_t=\{S_1,S_2, \cdots,S_n\}
$$

定义动作为分发当前任务，动作空间为

$$
A=\{a_1,a_2, \cdots, a_n\}
$$

下一个状态由当前状态和当前动作共同决定

$$
S_{t+1} \leftarrow S_t, A_t
$$

区别于一般的强化学习环境，由于任务刚刚装载，还不能获得其在任务执行时的信息，也就是说此时的状态 $S_{t+1}$ 不等同于下次进行动作决策时的状态 $S'_{t+1}$，故而也不可以直接在此时得到奖励

$$
R_t  \leftarrow S_t, A_t
$$

基于这个问题，我们引入 Token 函数，用于评估在任务执行过程中，该Worker的表现，作为动态奖励，在下次进行动作决策时作为参考，它包含速度奖励、降温奖励、空闲待命奖励三个维度

最终奖励函数为包含可用CPU、当前温度、任务设备适配度等静态参数，以及 Token 函数这个在整个运行时积累的信息奖惩

$$
R_i = W_{token} \cdot Token\_Score
            + W_{cpu} \cdot Available\_CPU
            + W_{thermal} \cdot Thermal
            + W_{capability} \cdot Capability
$$

最终采取类似于最优Bellman公式的方法，选择当前综合奖励最高的Worker

$$
A_t = a_i \quad \text{where} \quad i = \underset{j}{\operatorname{arg\,max}} \, R_j
$$

### 使用方式

conda activate maro
python -m maro --workers 3

![1779682557596](image/README/1779682557596.png)

### 未来工作

- 补全用户提交向Master提交任务
- 建立数据通信协议，包括待编译项目、模型参数等数据
- 在真实环境进行部署
