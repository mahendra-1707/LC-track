// Approach endpoints are road nodes on opposite sides of the same OSM crossing.
// Each list includes every mapped track node on that road.
const sites = {
    Baddihalli: {tracks:["3664344005","7437759749"], ends:["7433963041","3673270652"]},
    Maidala: {tracks:["7442100650","7442099616","7442100649"], ends:["5074985601","5074985600"]},
    Heggere: {tracks:["3899914448","10792718491"], ends:["9165017442","3899914449"]},
    Mallasandra: {tracks:["6088420294","7436971618"], ends:["9956262886","313211377"]}
};

function project(p,a,b) {
    const xScale=111195*Math.cos(p[0]*Math.PI/180);
    const x=(a[1]-p[1])*xScale, y=(a[0]-p[0])*111195;
    const dx=(b[1]-a[1])*xScale, dy=(b[0]-a[0])*111195;
    const t=Math.max(0,Math.min(1,-(x*dx+y*dy)/(dx*dx+dy*dy||1)));
    return {t,distance:Math.hypot(x+t*dx,y+t*dy)};
}

function distance(a,b){return project(a,b,b).distance;}

let graphPromise;
async function graph() {
    if(!graphPromise) graphPromise=fetch(new URL("./roads.json",import.meta.url)).then(async response=>{
        if(!response.ok)throw Error("Local road map unavailable.");
        const {nodes,ways}=await response.json();
        const edges=new Map(), segments=[];
        for(const way of ways){
            const forward=way.direction!=="-1",reverse=!["yes","true","1"].includes(way.direction);
            for(let i=1;i<way.nodes.length;i++){
                const a=way.nodes[i-1], b=way.nodes[i], metres=distance(nodes[a],nodes[b]);
                if(!edges.has(a))edges.set(a,[]);
                if(!edges.has(b))edges.set(b,[]);
                if(forward)edges.get(a).push([b,metres]);
                if(reverse)edges.get(b).push([a,metres]);
                segments.push({a,b,forward,reverse,metres});
            }
        }
        return {nodes,edges,segments};
    }).catch(error=>{graphPromise=null;throw error;});
    return graphPromise;
}

// One search finds both approaches while excluding closed tracks from traversal.
function paths(network,seeds,blocked,ends,excluded=null){
    const costs=new Map(),previous=new Map(),pending=new Set(),remaining=new Set(ends);
    for(const [node,cost] of seeds){
        if(!blocked.has(node)){costs.set(node,cost);pending.add(node);}
    }
    while(pending.size && remaining.size){
        let node;
        for(const candidate of pending)if(node===undefined || costs.get(candidate)<costs.get(node))node=candidate;
        pending.delete(node);
        remaining.delete(node);
        for(const [other,length] of network.edges.get(node)||[]){
            if (excluded && excluded.has(node+"|"+other)) continue;
            const cost=costs.get(node)+length;
            if(!blocked.has(other) && cost<(costs.get(other)??Infinity)){
                costs.set(other,cost);previous.set(other,node);pending.add(other);
            }
        }
    }
    return ends.map(end=>{
        if(!costs.has(end))return null;
        const ids=[end];
        while(previous.has(ids.at(-1)))ids.push(previous.get(ids.at(-1)));
        ids.reverse();
        return {metres:costs.get(end),ids,points:ids.map(id=>network.nodes[id])};
    });
}

function localAlternatives(network,seeds,blocked,end,start,unsafePoints) {
    const [first]=paths(network,seeds,blocked,[end]);
    if(!first) return [];
    const alternatives=[], signatures=new Set(), pathsByRoute=[];
    function add(candidate) {
        if (!candidate || signatures.has(candidate.ids.join("|"))) return;
        const route=roadRoute([start,...candidate.points],candidate.metres);
        if (!clearOfTracks(route.geometry.coordinates,unsafePoints)) return;
        const edges=new Set(candidate.ids.slice(1).map((id,i)=>candidate.ids[i]+"|"+id));
        const tooSimilar=pathsByRoute.some(previous=>{
            let shared=0;
            for(const edge of edges) if(previous.has(edge)) shared++;
            return shared/Math.max(edges.size,previous.size) > 0.9;
        });
        if (tooSimilar) return;
        alternatives.push(route);
        pathsByRoute.push(edges);
        signatures.add(candidate.ids.join("|"));
    }
    add(first);
    const stride=Math.max(1,Math.floor((first.ids.length-1)/24));
    for(let i=0;i<first.ids.length-1;i+=stride) {
        const excluded=new Set([first.ids[i]+"|"+first.ids[i+1]]);
        add(paths(network,seeds,blocked,[end],excluded)[0]);
    }
    return alternatives.sort((a,b)=>a.distance-b.distance).slice(0,3);
}

function roadRoute(points,metres){
    return {distance:metres,geometry:{type:"LineString",coordinates:points.map(([lat,lon])=>[lon,lat])}};
}
function clearOfTracks(coords,tracks){
    const points=coords.map(([lon,lat])=>[lat,lon]);
    return !points.some((p,i)=>i && tracks.some(track=>project(track,points[i-1],p).distance<12));
}
async function regional(start,end){
    const coord=p=>p[1]+","+p[0];
    const url="https://router.project-osrm.org/route/v1/driving/"+coord(start)+";"+coord(end)+"?overview=full&geometries=geojson&alternatives=true";
    const response=await fetch(url,{signal:AbortSignal.timeout(12000)});
    if(!response.ok)throw Error("Regional road routing is unavailable.");
    const result=await response.json();
    return (result.routes||[]).filter(r=>{
        const last=r.geometry.coordinates.at(-1);
        return distance([last[1],last[0]],end)<20;
    });
}

export async function simulationApproach(name) {
    const site=sites[name];
    if(!site) throw Error("No mapped approach on both sides of "+name+" is available.");
    return (await graph()).nodes[site.ends[0]];
}

export async function closedGateRoutes(origin,name,closed){
    const site=sites[name];
    if(!site)throw Error("No mapped approach on both sides of "+name+" is available.");
    const net=await graph(),blocked=new Set(),trackPoints=[];
    for(const gate of closed){
        const tracked=sites[gate.name]?.tracks||[];
        for(const id of tracked){blocked.add(id);trackPoints.push(net.nodes[id]);}
        if(!tracked.length)trackPoints.push([gate.latitude,gate.longitude]);
    }
    for(const id of site.tracks)blocked.add(id);
    // Also screen unmapped legacy crossing markers when their status is CLOSED.
    const unlinked=closed.filter(g=>!sites[g.name]).map(g=>[g.latitude,g.longitude]);
    let nearest;
    for(const edge of net.segments){
        const hit=project(origin,net.nodes[edge.a],net.nodes[edge.b]);
        if(!nearest || hit.distance<nearest.distance)nearest={...edge,...hit};
    }
    const ends=site.ends.map(id=>net.nodes[id]);
    let near, options;
    if(nearest && nearest.distance<=45){
        const {a,b,t,metres,forward,reverse}=nearest;
        if(blocked.has(a)&&blocked.has(b))throw Error("Location is on the crossing. Choose a starting point on an approach road.");
        const seeds=[];
        if(forward || t>0.99999)seeds.push([b,(1-t)*metres]);
        if(reverse || t<0.00001)seeds.push([a,t*metres]);
        const routes=paths(net,seeds,blocked,site.ends);
        if(routes.some(Boolean)){
            near=(routes[0]?.metres??Infinity)<=(routes[1]?.metres??Infinity)?0:1;
            const far=routes[1-near];
            if(far){
                const start=net.nodes[a].map((v,i)=>v+t*(net.nodes[b][i]-v));
                const detour=roadRoute([start,...far.points],far.metres);
                if(clearOfTracks(detour.geometry.coordinates,unlinked)) {
                    return localAlternatives(net,seeds,blocked,site.ends[1-near],start,unlinked);
                }
            }
        }
    }
    // Outside the local graph, compare reachable approaches using real driving routes.
    options=await Promise.all(ends.map(end=>regional(origin,end)));
    options=options.map(routes=>routes.filter(r=>clearOfTracks(r.geometry.coordinates,trackPoints)).sort((a,b)=>a.distance-b.distance));
    if(near===undefined){
        if(!options.some(r=>r.length))return [];
        near=(options[0][0]?.distance??Infinity)<=(options[1][0]?.distance??Infinity)?0:1;
    }
    if(options[1-near].length)return options[1-near].sort((a,b)=>a.distance-b.distance).slice(0,3);
    const feeder=options[near][0];
    if(!feeder)return [];
    const join=feeder.geometry.coordinates.at(-1);
    if(distance([join[1],join[0]],ends[near])>3)return [];
    return localAlternatives(net,[[site.ends[near],0]],blocked,site.ends[1-near],ends[near],unlinked)
        .map(tail=>({
            distance:feeder.distance+tail.distance,
            geometry:{type:"LineString",coordinates:feeder.geometry.coordinates.concat(tail.geometry.coordinates)}
        }))
        .filter(route=>clearOfTracks(route.geometry.coordinates,unlinked));
}
