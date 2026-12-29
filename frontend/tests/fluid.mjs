import assert from "node:assert/strict"

import {balance} from "../src/fluid.ts"


const at = t=>
  new Date(t*1000).toISOString()


const row = (
  t,
  code,
  n,
  a,
  unit="mL",
  patient="demo",
)=>({

  id:String(t),

  patient_id:patient,

  observed_at:at(t),

  recorded_by:"Demo reviewer",

  readings:[
    {
      code,
      revision:1,
      unit,
      subject_ref:"patient",
      number_value:n,
      interval_start:a==null
        ?null
        :at(a),
    }
  ],

})


const run = (...p)=>
  balance(p,0,10000)


const x = row(4,"oral_intake",30,2)
const y = row(6,"urine_output",12)

let count=0

function check(name,fn){

  fn()

  count++

  console.log("PASS | "+name)
}


check("Basic balance",()=>{
  assert.equal(run(y,x).net,18)
})


check("Missing output",()=>{
  assert.equal(run(x).net,null)
})


check("Missing intake",()=>{
  assert.equal(run(y).net,null)
})


check("Duplicate measurements",()=>{
  assert.equal(run(x,y,x).input,null)
})


check("Overlapping intervals",()=>{
  assert.equal(
    run(x,y,row(5,"oral_intake",2,3)).net,
    null
  )
})


check("Adjacent intervals",()=>{
  assert.equal(
    run(x,y,row(5,"oral_intake",2,4)).net,
    20
  )
})


check("Missing recorded value",()=>{
  assert.equal(
    run(x,y,row(5,"iv_intake",null)).net,
    null
  )
})


check("Manual balance excluded",()=>{
  assert.equal(
    run(x,y,row(7,"fluid_balance",999)).net,
    18
  )
})


check("Crossing reporting boundary",()=>{
  assert.equal(
    run(x,y,row(11,"iv_intake",1,8)).net,
    null
  )
})


check("Start boundary excluded",()=>{
  assert.equal(
    run(x,y,row(0,"iv_intake",3)).net,
    18
  )
})


check("End boundary included",()=>{
  assert.equal(
    run(x,y,row(10,"iv_intake",3)).net,
    21
  )
})


check("Negative volume rejected",()=>{
  assert.equal(
    run(x,y,row(7,"iv_intake",-10)).net,
    null
  )
})


check("Incorrect unit rejected",()=>{
  assert.equal(
    run(x,y,row(7,"iv_intake",10,null,"L")).net,
    null
  )
})


check("Infusion rates excluded",()=>{
  assert.equal(
    run(x,y,row(7,"infusion_rate",100,null,"mL/h")).net,
    18
  )
})


check("Urine flow rates excluded",()=>{
  assert.equal(
    run(x,y,row(7,"urine_flow",20,null,"mL/h")).net,
    18
  )
})


check("Weight adjusted rates excluded",()=>{
  assert.equal(
    run(x,y,row(
      7,
      "weight_adjusted_urine_flow",
      10,
      null,
      "mL/kg/h"
    )).net,
    18
  )
})


check("Zero intake preserved",()=>{
  assert.equal(
    run(row(3,"oral_intake",0),y).net,
    -12
  )
})


check("Zero output preserved",()=>{
  assert.equal(
    run(x,row(6,"urine_output",0)).net,
    30
  )
})


check("Multiple intake sources",()=>{
  assert.equal(
    run(
      x,
      y,
      row(7,"iv_intake",10),
      row(8,"enteral_intake",5),
      row(9,"blood_products",5),
    ).input,
    50
  )
})


check("Multiple output sources",()=>{
  assert.equal(
    run(
      x,
      y,
      row(7,"stool_output",10),
      row(8,"emesis",5),
      row(9,"drain_output",5),
      row(10,"estimated_blood_loss",10),
    ).output,
    42
  )
})


check("Empty history",()=>{
  assert.equal(run().net,null)
})


check("Cumulative balance",()=>{
  assert.equal(
    run(x,y).series.at(-1).net,
    18
  )
})


check("Chronological ordering",()=>{
  assert.equal(
    run(y,x).series[0].t,
    4000
  )
})


check("Invalid reporting window",()=>{
  assert.throws(
    ()=>balance([x,y],10000,0)
  )
})


check("Mixed patient protection",()=>{
  assert.throws(
    ()=>run(
      x,
      row(6,"urine_output",12,null,"mL","other")
    )
  )
})


console.log("")
console.log("Total fluid calculation tests:",count)
console.log("ALL FLUID CALCULATION TESTS PASSED!")
